from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Position(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Employee(models.Model):
    STATUS = [("active", "Active"), ("suspended", "Suspended"), ("left", "Left")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.SET_NULL)
    full_name = models.CharField(max_length=100)
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    position = models.ForeignKey(Position, on_delete=models.PROTECT)
    branch = models.ForeignKey("rooms.Branch", null=True, blank=True, on_delete=models.PROTECT)
    hired_on = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS, default="active")

    def save(self, *args, **kwargs):
        fields = ["department_id", "position_id", "status"]
        old = Employee.objects.filter(pk=self.pk).values(*fields).first()
        super().save(*args, **kwargs)
        if old != {f: getattr(self, f) for f in fields}:
            History.objects.create(
                employee=self, note=f"{self.department}, {self.position}, {self.status}")

    def __str__(self):
        return self.full_name


class History(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    note = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)


class Record(models.Model):
    KINDS = [("review", "Performance review"), ("document", "Employment document")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    kind = models.CharField(max_length=10, choices=KINDS)
    notes = models.TextField(help_text="For documents, note where the file is kept.")
    date = models.DateField()


class Shift(models.Model):
    name = models.CharField(max_length=30)
    starts = models.TimeField()
    ends = models.TimeField()

    def __str__(self):
        return f"{self.name} {self.starts:%H:%M}-{self.ends:%H:%M}"


class ShiftAssignment(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT)
    date = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "date"], name="one_shift_a_day")]


class Attendance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    date = models.DateField()
    time_in = models.DateTimeField()
    time_out = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "date"], name="one_attendance")]


class Leave(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    start = models.DateField()
    end = models.DateField()
    reason = models.CharField(max_length=100)
    status = models.CharField(max_length=10, default="pending")

    def clean(self):
        if self.start and self.end and self.end < self.start:
            raise ValidationError("End cannot be before start.")


class Payroll(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT)
    month = models.DateField(help_text="Use the first day of the month.")
    basic = models.DecimalField(max_digits=10, decimal_places=2)
    allowances = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "month"], name="one_payroll")]

    @property
    def net(self):
        return self.basic + self.allowances - self.deductions