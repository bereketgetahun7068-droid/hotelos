
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.test import TestCase
from django.utils import timezone

from accounting.models import JournalLine, post_all
from accounts.models import User
from billing.models import Invoice, Payment, balance, room_charge
from rooms.models import Hotel, Room, RoomType
from .models import Guest, Reservation


class HotelTests(TestCase):
    def setUp(self):
        hotel = Hotel.objects.create(name="Test Hotel", city="Addis Ababa")
        kind = RoomType.objects.create(name="Double", capacity=2, price=Decimal("1000"))
        self.room = Room.objects.create(hotel=hotel, room_type=kind, number="101")
        self.guest = Guest.objects.create(full_name="Test Guest", phone="0900000001")
        self.admin = User.objects.create_superuser("boss", "boss@example.com", "x-Strong-pass-1")
        today = timezone.localdate()
        self.booking = Reservation.objects.create(
            guest=self.guest, room=self.room, check_in=today,
            check_out=today + timedelta(days=2), id_verified=True)

    def test_double_booking_is_rejected(self):
        clash = Reservation(guest=self.guest, room=self.room,
                            check_in=self.booking.check_in,
                            check_out=self.booking.check_out)
        with self.assertRaises(ValidationError):
            clash.full_clean()

    def test_stay_from_check_in_to_invoice(self):
        self.client.force_login(self.admin)
        base = f"/frontdesk/{self.booking.pk}"
        self.client.post(f"{base}/check-in/")
        self.assertEqual(balance(self.booking), Decimal("2530.00"))

        self.client.post(f"{base}/check-out/")  # unpaid, so refused
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "checked_in")

        Payment.objects.create(reservation=self.booking, amount=Decimal("2530.00"),
                               method="cash")
        self.client.post(f"{base}/check-out/")
        self.booking.refresh_from_db()
        self.room.refresh_from_db()
        self.assertEqual(self.booking.status, "checked_out")
        self.assertEqual(self.room.cleaning, "dirty")
        self.assertTrue(Invoice.objects.filter(reservation=self.booking).exists())

        post_all()
        sums = JournalLine.objects.aggregate(d=Sum("debit"), c=Sum("credit"))
        self.assertEqual(sums["d"], sums["c"])

    def test_guest_cannot_open_staff_pages(self):
        self.client.force_login(User.objects.create_user("visitor", password="x-Strong-pass-1"))
        for url in ["/dashboard/", "/frontdesk/", "/finance/", "/pos/"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_every_page_opens(self):
        self.client.force_login(self.admin)
        pages = ["/", "/search/", "/dashboard/", "/frontdesk/", "/frontdesk/walk-in/",
                 f"/frontdesk/{self.booking.pk}/", f"/bill/{self.booking.pk}/",
                 "/guests/", f"/guests/{self.guest.pk}/", "/housekeeping/", "/pos/",
                 "/pos/kitchen/", "/stock/", "/stock/purchasing/", "/my-work/",
                 "/maintenance/", "/services/", "/finance/", "/reports/",
                 "/notifications/", "/contact/", "/admin/"]
        for url in pages:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_price_change_keeps_booked_rate(self):
        self.room.room_type.price = Decimal("2000")
        self.room.room_type.save()
        self.booking.refresh_from_db()
        self.assertEqual(room_charge(self.booking), Decimal("2000.00"))

    def test_late_cancel_charges_one_night(self):
        self.client.force_login(self.admin)
        self.client.post(f"/frontdesk/{self.booking.pk}/cancel/")
        self.assertEqual(balance(self.booking), Decimal("1265.00"))

    def test_login_locks_after_five_failures(self):
        for _ in range(5):
            self.assertFalse(self.client.login(username="boss", password="wrong"))
        self.assertFalse(self.client.login(username="boss", password="x-Strong-pass-1"))
