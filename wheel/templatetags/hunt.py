import random

from django import template
from django.middleware.csrf import get_token
from django.urls import reverse
from django.utils.html import format_html

from wheel import hunt

register = template.Library()


@register.simple_tag(takes_context=True)
def hunt_ticket(context, page):
    """Renders the hidden ticket for `page` (random spot on every render) unless already found / wheel disabled."""
    request = context.get("request")
    cfg = context.get("site_cfg")
    if request is None or cfg is None or not cfg.wheel_enabled or page not in hunt.active_keys():
        return ""
    if page in request.session.get("hunt_found", []):
        return ""
    side = random.choice(["left", "right"])
    return format_html(
        '<form class="hunt" method="post" action="{}" data-hunt style="top:{}%;{}:{}%">'
        '<input type="hidden" name="csrfmiddlewaretoken" value="{}">'
        '<input type="hidden" name="token" value="{}">'
        '<button type="submit" class="hunt__btn" aria-label="بلیت شانس"><svg class="ic"><use href="#i-ticket"/></svg></button></form>',
        reverse("wheel:ticket"), random.randint(7, 92), side, random.randint(2, 93), get_token(request), hunt.make_token(page),
    )
