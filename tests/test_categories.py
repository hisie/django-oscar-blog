from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from oscar_blog.models import Author, Category, Post

pytestmark = pytest.mark.django_db


def make_post(slug, days=1, **kwargs):
    return Post.objects.create(
        title=slug.title(),
        slug=slug,
        body=kwargs.pop("body", "Body."),
        status=Post.Status.PUBLISHED,
        published_at=timezone.now() - timedelta(days=days),
        **kwargs,
    )


def titles(posts):
    return [post.title for post in posts]


def test_the_marked_post_is_featured_and_left_out_of_the_list(client):
    make_post("new", days=1)
    make_post("marked", days=5, is_featured=True)

    response = client.get(reverse("blog:post-list"))

    assert response.context["featured"].title == "Marked"
    assert titles(response.context["posts"]) == ["New"]


def test_without_a_marked_post_the_newest_is_featured(client):
    make_post("older", days=5)
    make_post("new", days=1)

    response = client.get(reverse("blog:post-list"))

    assert response.context["featured"].title == "New"


def test_marking_a_post_unmarks_the_previous_one():
    first = make_post("first", is_featured=True)
    make_post("second", is_featured=True)

    first.refresh_from_db()
    assert not first.is_featured


def test_category_and_search_filters_have_no_featured_post(client):
    care = Category.objects.create(name="Care", slug="care")
    Category.objects.create(name="Empty", slug="empty")
    make_post("watering", category=care, is_featured=True)
    make_post("decoration", body="Shelves.")

    by_category = client.get(reverse("blog:post-list"), {"category": "care"})
    by_text = client.get(reverse("blog:post-list"), {"q": "shelves"})

    assert titles(by_category.context["posts"]) == ["Watering"]
    assert by_category.context["featured"] is None
    assert by_category.context["current_category"] == care
    assert [c.name for c in by_category.context["categories"]] == ["Care"]
    assert titles(by_text.context["posts"]) == ["Decoration"]


def test_more_posts_puts_the_same_category_first(client):
    care = Category.objects.create(name="Care", slug="care")
    post = make_post("watering", category=care)
    make_post("newest", days=1)
    make_post("light", days=9, category=care)

    response = client.get(post.get_absolute_url())

    assert titles(response.context["more_posts"]) == ["Light", "Newest"]


def test_reading_time_and_byline():
    post = make_post("long", body="<p>" + "word " * 600 + "</p>")
    assert post.reading_time == 3
    assert post.byline_name == ""

    post.byline = Author.objects.create(name="Paula")
    assert post.byline_name == "Paula"


def test_dashboard_creates_a_category(client, django_user_model):
    staff = django_user_model.objects.create_superuser(
        username="admin", email="admin@example.com", password="pw"
    )
    client.force_login(staff)

    client.post(
        reverse("dashboard:blog-category-create"),
        {"name": "Guides", "slug": "guides", "position": 1},
    )
    listing = client.get(reverse("dashboard:blog-category-list"))

    assert Category.objects.get().name == "Guides"
    assert "Guides" in listing.content.decode()


def test_dashboard_deletes_an_author(client, django_user_model):
    staff = django_user_model.objects.create_superuser(
        username="admin", email="admin@example.com", password="pw"
    )
    client.force_login(staff)
    author = Author.objects.create(name="Paula")

    client.post(reverse("dashboard:blog-author-delete", args=[author.pk]))

    assert not Author.objects.exists()
