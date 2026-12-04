from django.contrib import admin

from .models import Banner, HomepageSection, NewsletterSubscriber, SiteAppearance, SiteSettings

admin.site.register(SiteSettings)
admin.site.register(SiteAppearance)
admin.site.register(Banner)
admin.site.register(HomepageSection)
admin.site.register(NewsletterSubscriber)
