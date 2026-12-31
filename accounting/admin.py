from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from .models import Account, ClosedPeriod, JournalEntry, JournalLine


class Balanced(BaseInlineFormSet):
    def clean(self):
        super().clean()
        rows = [f.cleaned_data for f in self.forms if f.cleaned_data.get("account")]
        if any(r["debit"] < 0 or r["credit"] < 0 or bool(r["debit"]) == bool(r["credit"])
               for r in rows):
            raise ValidationError("Each line needs a debit or a credit, not both.")
        if not rows or sum(r["debit"] for r in rows) != sum(r["credit"] for r in rows):
            raise ValidationError("Debits must equal credits.")


class Lines(admin.TabularInline):
    model = JournalLine
    formset = Balanced
    fields = ["account", "debit", "credit"]


@admin.register(JournalEntry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ["date", "memo"]
    inlines = [Lines]

    def has_change_permission(self, request, obj=None):
        return obj is None

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Account, ClosedPeriod])