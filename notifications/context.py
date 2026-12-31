from rooms.models import RoomType

from .models import Content


def site_content(request):
    def part(name):
        return Content.objects.filter(section=name)

    return {"hero": part("hero").first(), "offers": part("offer"),
            "facilities": part("facility"), "gallery": part("gallery"),
            "food": part("food"), "faqs": part("faq"),
            "room_types": RoomType.objects.order_by("price")}