"""A published post with no publish date is live at once; with a date, from then."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from oscar_blog.models import Post

pytestmark = pytest.mark.django_db


def make(slug, status=Post.Status.PUBLISHED, **kwargs):
    return Post.objects.create(title=slug.title(), slug=slug, body="Body.", status=status, **kwargs)


def test_a_published_post_without_a_date_is_live(client):
    post = make("riego")

    assert post.published_at is None
    assert post.is_published
    assert post in Post.objects.published()
    assert client.get(reverse("blog:post-detail", args=["riego"])).status_code == 200


def test_a_draft_or_a_future_date_is_not_live(client):
    make("borrador", status=Post.Status.DRAFT)
    scheduled = make("pronto", published_at=timezone.now() + timedelta(days=2))

    assert not scheduled.is_published
    assert list(Post.objects.published()) == []
    assert client.get(reverse("blog:post-detail", args=["pronto"])).status_code == 404


def test_an_undated_post_can_be_the_featured_one(client):
    make("luz", published_at=timezone.now() - timedelta(days=3))
    make("riego", is_featured=True)

    response = client.get(reverse("blog:post-list"))

    assert response.context["featured"].slug == "riego"


def test_an_undated_post_is_ordered_by_its_creation(client):
    old = make("luz", published_at=timezone.now() - timedelta(days=3))
    new = make("riego")

    assert list(Post.objects.published().newest_first()) == [new, old]
    assert new.shown_date == new.date_created
    assert old.shown_date == old.published_at
