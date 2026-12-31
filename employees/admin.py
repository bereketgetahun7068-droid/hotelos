from django.contrib import admin

from .models import (Attendance, Department, Employee, History, Leave, Payroll,
                     Position, Record, Shift, ShiftAssignment)

admin.site.register([Department, Position, Employee, Record, Shift,
                     ShiftAssignment, Attendance, Leave, Payroll, History])