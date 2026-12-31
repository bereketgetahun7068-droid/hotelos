import csv
import uuid

from django import forms
from django.contrib import messages
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.models import record
from accounts.permissions import role_required
from .models import Account, JournalLine, post, post_all, till


class ExpenseForm(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    category = forms.ModelChoiceField(Account.objects.filter(kind="expense"))
    amount = forms.DecimalField(min_value=0.01, max_digits=12, decimal_places=2)
    paid_from = forms.ChoiceField(choices=[("cash", "Cash"), ("bank", "Bank")])
    description = forms.CharField(max_length=150)


def balances(start=None, end=None):
    lines = JournalLine.objects.all()
    if start:
        lines = lines.filter(entry__date__gte=start)
    if end:
        lines = lines.filter(entry__date__lte=end)
    rows = list(lines.values("account__code", "account__name", "account__kind")
                .annotate(debit=Sum("debit"), credit=Sum("credit"))
                .order_by("account__code"))
    for r in rows:
        sign = 1 if r["account__kind"] in ["asset", "expense"] else -1
        r["net"] = sign * (r["debit"] - r["credit"])
    return rows


@role_required("Manager", "Accountant")
def finance(request):
    form = ExpenseForm(request.POST if "expense" in request.POST else None)
    if request.method == "POST":
        if "post" in request.POST:
            post_all()
            messages.success(request, "Transactions posted.")
        elif "match" in request.POST:
            JournalLine.objects.filter(
                pk=request.POST["match"], account__code="1010").update(reconciled=True)
            record(request, "reconciled", request.POST["match"])
        elif form.is_valid():
            d = form.cleaned_data
            post(f"expense:{uuid.uuid4().hex}", d["date"], d["description"],
                 (d["category"], d["amount"], 0), (till(d["paid_from"]), 0, d["amount"]))
            record(request, "expense", d["amount"])
        else:
            messages.error(request, "Check the expense.")
        return redirect("finance")

    rows = balances(end=timezone.localdate())
    if request.GET.get("export"):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = "attachment; filename=trial_balance.csv"
        writer = csv.writer(response)
        writer.writerow(["Code", "Account", "Debit", "Credit"])
        for r in rows:
            writer.writerow([r["account__code"], r["account__name"], r["debit"], r["credit"]])
        return response

    def total(kind):
        return sum(r["net"] for r in rows if r["account__kind"] == kind)

    profit = total("income") - total("expense")
    return render(request, "finance.html", {
        "rows": rows, "form": ExpenseForm(), "profit": profit,
        "debit": sum(r["debit"] for r in rows), "credit": sum(r["credit"] for r in rows),
        "assets": total("asset"), "liabilities": total("liability"),
        "equity": total("equity") + profit,
        "bank": JournalLine.objects.filter(account__code="1010", reconciled=False)
        .select_related("entry")})