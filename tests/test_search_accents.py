"""The article search ignores case and accents."""

import pytest
from django.urls import reverse

from oscar_blog.models import Post, fold

pytestmark = pytest.mark.django_db


def make(slug, title, **kwargs):
    return Post.objects.create(
        title=title, slug=slug, body=kwargs.pop("body", "Body."), status=Post.Status.PUBLISHED, **kwargs
    )


def test_fold_drops_accents_and_case_but_keeps_the_enye():
    assert fold("JARDÍN Ácido ü") == "jardin acido u"
    assert fold("Caña") == "caña"
    assert fold("CAÑA") == "caña"
    assert fold("cana") != fold("caña")


def test_a_search_without_accents_finds_a_title_with_them():
    make("jardin", "Un jardín en casa")
    make("riego", "Riego")

    assert [p.slug for p in Post.objects.search("jardin")] == ["jardin"]
    assert [p.slug for p in Post.objects.search("JARDÍN")] == ["jardin"]
    assert [p.slug for p in Post.objects.search("Jardín")] == ["jardin"]


def test_a_search_with_accents_finds_text_without_them():
    make("riego", "Riego", excerpt="Cuanta agua necesita.")

    assert [p.slug for p in Post.objects.search("cuánta")] == ["riego"]


def test_the_excerpt_and_the_text_of_the_body_are_searched_but_not_its_tags():
    make("a", "A", excerpt="Sol de mediodía")
    make("b", "B", body='<p class="intro">Hojas &aacute;cidas</p>')

    assert [p.slug for p in Post.objects.search("mediodia")] == ["a"]
    assert [p.slug for p in Post.objects.search("acidas")] == ["b"]
    assert list(Post.objects.search("intro")) == []


def test_the_enye_is_not_the_n():
    make("cana", "Caña de azúcar")

    assert [p.slug for p in Post.objects.search("caña")] == ["cana"]
    assert list(Post.objects.search("cana")) == []


def test_an_empty_search_keeps_everything_and_the_list_view_uses_it(client):
    make("jardin", "Un jardín en casa")
    make("riego", "Riego")

    assert Post.objects.search("  ").count() == 2
    response = client.get(reverse("blog:post-list"), {"q": "jardin"})
    assert [p.slug for p in response.context["posts"]] == ["jardin"]
    assert response.context["featured"] is None  # a search has no featured post
