import time

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.ratelimit import client_ip, hit
from core.utils import normalize_phone

from .forms import NewTicketForm, ReplyForm, TrackTicketForm
from .models import Ticket, TicketMessage

ACCESS_TTL = 60 * 60  # seconds a verified ticket stays readable in this session


def _grant(request, number):
    access = request.session.get("ticket_access", {})
    access[number] = int(time.time())
    request.session["ticket_access"] = access


def _has_access(request, ticket) -> bool:
    ts = request.session.get("ticket_access", {}).get(ticket.number)
    return bool(ts and time.time() - ts < ACCESS_TTL)


def new_ticket(request):
    form = NewTicketForm(request.POST or None)
    if request.method == "POST":
        if not hit("ticket-new", client_ip(request), 5, 3600):
            messages.error(request, "تعداد تیکت‌های ثبت‌شده زیاد بود؛ بعداً دوباره تلاش کنید.")
        elif form.is_valid():
            d = form.cleaned_data
            ticket = Ticket.objects.create(
                name=d["name"], phone=d["phone"], email=d["email"], category=d["category"],
                title=d["title"], order_code=d["order_code"].strip().upper())
            TicketMessage.objects.create(ticket=ticket, author_type=TicketMessage.CUSTOMER, body=d["body"])
            _grant(request, ticket.number)
            messages.success(request, f"تیکت شما ثبت شد. شماره تیکت: {ticket.number}")
            return redirect("support:detail", number=ticket.number)
    return render(request, "support/new.html", {"form": form})


def track_ticket(request):
    form = TrackTicketForm(request.POST or None)
    if request.method == "POST":
        if not hit("ticket-track", client_ip(request), 8, 600):
            messages.error(request, "تلاش‌های ناموفق زیاد بود؛ چند دقیقه بعد دوباره امتحان کنید.")
        elif form.is_valid():
            number = form.cleaned_data["number"].strip().upper()
            phone = normalize_phone(form.cleaned_data["phone"])
            ticket = Ticket.objects.filter(number=number, phone=phone).first()
            if ticket:
                _grant(request, ticket.number)
                return redirect("support:detail", number=ticket.number)
            messages.error(request, "تیکتی با این مشخصات پیدا نشد.")
    return render(request, "support/track.html", {"form": form})


def ticket_detail(request, number):
    ticket = get_object_or_404(Ticket, number=number)
    if not _has_access(request, ticket):
        messages.info(request, "برای مشاهده تیکت، شماره تیکت و شماره موبایل را وارد کنید.")
        return redirect("support:track")
    return render(request, "support/detail.html", {"ticket": ticket, "messages_list": ticket.messages.all(), "form": ReplyForm()})


@require_POST
def ticket_reply(request, number):
    ticket = get_object_or_404(Ticket, number=number)
    if not _has_access(request, ticket):
        return redirect("support:track")
    if not ticket.is_open:
        messages.error(request, "این تیکت بسته شده است؛ برای موضوع جدید تیکت تازه ثبت کنید.")
        return redirect("support:detail", number=number)
    if not hit("ticket-reply", ticket.number, 10, 3600):
        messages.error(request, "تعداد پاسخ‌ها زیاد است؛ کمی بعد تلاش کنید.")
        return redirect("support:detail", number=number)
    form = ReplyForm(request.POST)
    if form.is_valid():
        TicketMessage.objects.create(ticket=ticket, author_type=TicketMessage.CUSTOMER, body=form.cleaned_data["body"])
        ticket.status = Ticket.CUSTOMER_REPLY
        ticket.save(update_fields=["status", "updated_at"])
        messages.success(request, "پاسخ شما ارسال شد.")
    else:
        messages.error(request, "متن پاسخ نامعتبر است.")
    return redirect("support:detail", number=number)
