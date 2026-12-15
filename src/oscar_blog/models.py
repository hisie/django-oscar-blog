import html
import unicodedata

from django.conf import settings
from django.db import models
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.translation import gettext_lazy as _
from taggit.managers import TaggableManager

WORDS_PER_MINUTE = 200


def fold(text):
    """Lower case, without accents, for searching: "Jardín" and "JARDIN" both give
    "jardin". The ñ is a letter of its own in Spanish and is kept ("caña" is not "cana")."""
    folded = []
    for char in unicodedata.normalize("NFD", text):
        if unicodedata.combining(char) and not (char == "\u0303" and folded and folded[-1] in "nN"):
            continue
        folded.append(char)
    return unicodedata.normalize("NFC", "".join(folded)).casefold()


class Category(models.Model):
    """What an article is about; the list can be filtered by it. A post has at
    most one (for free-form labels there are tags)."""

    name = models.CharField(_("name"), max_length=100)
    slug = models.SlugField(_("slug"), max_length=100, unique=True)
    position = models.PositiveSmallIntegerField(
        _("position"), default=0, help_text=_("Categories are listed from the lowest number.")
    )

    class Meta:
        verbose_name = _("category")
        verbose_name_plural = _("categories")
        ordering = ("position", "name")

    def __str__(self):
        return self.name


class Author(models.Model):
    """The signature of an article, with the short biography shown under it."""

    name = models.CharField(_("name"), max_length=100)
    bio = models.CharField(_("biography"), max_length=300, blank=True)

    class Meta:
        verbose_name = _("author signature")
        verbose_name_plural = _("author signatures")
        ordering = ("name",)

    def __str__(self):
        return self.name


class PostQuerySet(models.QuerySet):
    def published(self):
        """Posts visible to an anonymous storefront visitor: status is
        published *and* either no publish date (live at once) or one that has
        arrived — a post can be marked published ahead of time and stay hidden
        until then, same "activated but not yet live" shape as
        catalogue.Product's web_activated field."""
        return self.filter(status=Post.Status.PUBLISHED).filter(
            models.Q(published_at__isnull=True) | models.Q(published_at__lte=timezone.now())
        )

    def newest_first(self):
        """By the date a post shows (see `Post.shown_date`): a post without a
        publish date counts from its creation, instead of sorting first or last
        as a missing value would."""
        return self.order_by(Coalesce("published_at", "date_created").desc(), "-date_created")

    def search(self, text):
        """Posts with `text` in their title, excerpt or body, ignoring case and
        accents (and the body's HTML tags). Done in Python over this queryset's own
        posts, so it works on any database (an "unaccent" in SQL needs one that has
        it); a blog is small enough for that."""
        needle = fold(text.strip())
        if not needle:
            return self
        candidates = self.model._default_manager.filter(pk__in=self.values("pk")).values_list(
            "pk", "title", "excerpt", "body"
        )
        found = [
            pk
            for pk, title, excerpt, body in candidates
            if needle in fold(" ".join((title, excerpt, html.unescape(strip_tags(body)))))
        ]
        return self.filter(pk__in=found)


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    title = models.CharField(_("title"), max_length=255)
    slug = models.SlugField(_("slug"), max_length=255, unique=True)
    excerpt = models.TextField(
        _("excerpt"),
        blank=True,
        help_text=_("Short summary shown in listings and used as a default meta description."),
    )
    body = models.TextField(_("body"))
    featured_image = models.ImageField(
        _("featured image"), upload_to="blog/posts/%Y/%m/%d", blank=True
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("author"),
        related_name="blog_posts",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    status = models.CharField(
        _("status"), max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    published_at = models.DateTimeField(
        _("published at"),
        null=True,
        blank=True,
        help_text=_(
            "Leave empty to publish as soon as the status is Published. "
            "With a date, the post appears once it has passed."
        ),
    )

    category = models.ForeignKey(
        Category,
        verbose_name=_("category"),
        related_name="posts",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    byline = models.ForeignKey(
        Author,
        verbose_name=_("signed by"),
        related_name="posts",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text=_("Shown as the article's author, with the biography."),
    )
    is_featured = models.BooleanField(
        _("featured"),
        default=False,
        help_text=_("Shown large on top of the list. Marking a post unmarks the previous one."),
    )

    meta_keywords = models.CharField(_("meta keywords"), max_length=500, blank=True)
    meta_title = models.CharField(_("meta title"), max_length=255, blank=True)
    meta_description = models.CharField(_("meta description"), max_length=255, blank=True)

    # Products the post mentions, so a post can link out to them and a
    # product can (later) show which posts raise information about it —
    # deliberately a plain M2M, not ordered: a post's own body/links carry
    # any narrative ordering, this is just "which products are related".
    related_products = models.ManyToManyField(
        "catalogue.Product",
        verbose_name=_("related products"),
        related_name="blog_posts",
        blank=True,
    )

    tags = TaggableManager(blank=True)

    date_created = models.DateTimeField(_("date created"), auto_now_add=True)
    date_updated = models.DateTimeField(_("date updated"), auto_now=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = _("post")
        verbose_name_plural = _("posts")
        ordering = ("-published_at", "-date_created")

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_featured:
            Post.objects.filter(is_featured=True).exclude(pk=self.pk).update(is_featured=False)

    def get_absolute_url(self):
        return reverse("blog:post-detail", kwargs={"slug": self.slug})

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED and (
            self.published_at is None or self.published_at <= timezone.now()
        )

    @property
    def shown_date(self):
        """The date to show: the publish date, else the day it was created."""
        return self.published_at or self.date_created

    @property
    def reading_time(self):
        """Minutes to read the body, at least one."""
        words = len(strip_tags(self.body.replace("<", " <")).split())
        return max(1, round(words / WORDS_PER_MINUTE))

    @property
    def byline_name(self):
        """The signature, else the name of the user who wrote it, else ""."""
        if self.byline:
            return self.byline.name
        return self.author.get_full_name() if self.author else ""

    def effective_meta_title(self):
        return self.meta_title or self.title

    def effective_meta_description(self):
        return self.meta_description or self.excerpt
