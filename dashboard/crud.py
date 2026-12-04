"""Generic list/create/edit/delete views so each admin section is ~10 lines of config."""
from dataclasses import dataclass, field
from typing import Callable

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.views.decorators.http import require_POST

from .decorators import staff_required, superuser_required


@dataclass
class Crud:
    key: str
    model: type
    form_class: type
    title: str
    columns: list  # [(header, attr_name | callable)]
    search_fields: tuple = ()
    formset_class: type | None = None
    extra_formsets: tuple = ()  # (context_key, Persian title, formset class)
    can_create: bool = True
    ordering: tuple = ()
    superuser_only: bool = False
    select_related: tuple = ()
    extra: dict = field(default_factory=dict)

    def _guard(self, view):
        return superuser_required(view) if self.superuser_only else staff_required(view)

    def _cell(self, obj, col):
        value = col(obj) if callable(col) else getattr(obj, col)
        if callable(value):
            value = value()
        if value is True:
            return "✓"
        if value is False or value is None or value == "":
            return "—"
        return value

    def list_view(self, request):
        qs = self.model.objects.all()
        if self.select_related:
            qs = qs.select_related(*self.select_related)
        q = (request.GET.get("q") or "").strip()
        if q and self.search_fields:
            cond = Q()
            for f in self.search_fields:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        page = Paginator(qs, 25).get_page(request.GET.get("page"))
        rows = [(o, [self._cell(o, c) for _, c in self.columns]) for o in page]
        return render(request, "dashboard/crud_list.html", {
            "crud": self, "page": page, "rows": rows, "headers": [h for h, _ in self.columns], "q": q,
            "nav": self.key})

    def edit_view(self, request, pk=None):
        obj = get_object_or_404(self.model, pk=pk) if pk else None
        if obj is None and not self.can_create:
            return redirect(f"dashboard:{self.key}_list")
        form = self.form_class(request.POST or None, request.FILES or None, instance=obj)
        formset = None
        if self.formset_class:
            formset = self.formset_class(request.POST or None, request.FILES or None, instance=obj)
        extra_formsets = {}
        for context_key, title, formset_class in self.extra_formsets:
            extra_formsets[context_key] = {
                "title": title,
                "formset": formset_class(request.POST or None, request.FILES or None, instance=obj),
            }
        if request.method == "POST":
            formsets_valid = (formset is None or formset.is_valid()) and all(
                item["formset"].is_valid() for item in extra_formsets.values()
            )
            if form.is_valid() and formsets_valid:
                try:
                    with transaction.atomic():
                        saved = form.save()
                        if formset is not None:
                            formset.instance = saved
                            formset.save()
                        for item in extra_formsets.values():
                            item["formset"].instance = saved
                            item["formset"].save()
                except IntegrityError:
                    messages.error(request, "ذخیره ممکن نشد: مقدار تکراری وجود دارد (مثلاً رنگ یا SKU تکراری).")
                except (ValidationError, ProtectedError) as exc:
                    messages.error(request, "ذخیره ممکن نشد: " + (" ".join(getattr(exc, "messages", [])) or "آیتم در سفارش‌ها استفاده شده است."))
                else:
                    messages.success(request, "ذخیره شد.")
                    return redirect(f"dashboard:{self.key}_list")
        return render(request, "dashboard/crud_form.html", {
            "crud": self, "form": form, "formset": formset, "extra_formsets": extra_formsets,
            "obj": obj, "nav": self.key})

    def delete_view(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk)
        try:
            obj.delete()
            messages.success(request, "حذف شد.")
        except ProtectedError:
            messages.error(request, "این مورد در سفارش‌ها یا داده‌های دیگر استفاده شده و قابل حذف نیست. به‌جای حذف، آن را غیرفعال/مخفی کنید.")
        return redirect(f"dashboard:{self.key}_list")

    def urls(self):
        k = self.key
        return [
            path(f"{k}/", self._guard(self.list_view), name=f"{k}_list"),
            path(f"{k}/new/", self._guard(self.edit_view), name=f"{k}_create"),
            path(f"{k}/<int:pk>/edit/", self._guard(self.edit_view), name=f"{k}_edit"),
            path(f"{k}/<int:pk>/delete/", self._guard(require_POST(self.delete_view)), name=f"{k}_delete"),
        ]
