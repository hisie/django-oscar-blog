from django.views.generic import DetailView, ListView

from oscar_blog.models import Category, Post


class VisiblePostMixin:
    """Staff see every post (draft or published, same "see everything
    regardless of activation" convention catalogue's browsable_dashboard()
    uses for staff); anonymous/customer visitors only see published ones —
    an unpublished slug 404s for them rather than 403ing, simplest correct
    behaviour for a page that shouldn't reveal it exists at all."""

    def get_queryset(self):
        qs = Post.objects.newest_first()
        if self.request.user.is_authenticated and self.request.user.is_staff:
            return qs
        return qs.published()


class PostListView(VisiblePostMixin, ListView):
    """The articles, filtered by ?category=, ?tag= and ?q=. Unfiltered, one of
    them (`featured`: the post marked so, else the newest) is set apart and left
    out of `posts`."""

    model = Post
    template_name = "oscar_blog/post_list.html"
    context_object_name = "posts"
    paginate_by = 9

    def _filters(self):
        return {name: self.request.GET.get(name, "").strip() for name in ("category", "tag", "q")}

    def get_featured(self):
        if not hasattr(self, "_featured"):
            # Never a draft, even for the staff who see drafts in the list.
            visible = Post.objects.published().newest_first().select_related("category", "byline", "author")
            self._featured = None
            if not any(self._filters().values()):
                self._featured = visible.filter(is_featured=True).first() or visible.first()
        return self._featured

    def get_queryset(self):
        qs = super().get_queryset().select_related("category").prefetch_related("tags")
        filters = self._filters()
        if filters["category"]:
            qs = qs.filter(category__slug=filters["category"])
        if filters["tag"]:
            qs = qs.filter(tags__slug=filters["tag"])
        if filters["q"]:
            qs = qs.search(filters["q"])
        if featured := self.get_featured():
            qs = qs.exclude(pk=featured.pk)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filters = self._filters()
        categories = list(Category.objects.filter(posts__in=super().get_queryset()).distinct())
        context["categories"] = categories
        context["current_category"] = next(
            (c for c in categories if c.slug == filters["category"]), None
        )
        context["current_tag"] = filters["tag"]
        context["query"] = filters["q"]
        context["featured"] = self.get_featured() if context["page_obj"].number == 1 else None
        return context


class PostDetailView(VisiblePostMixin, DetailView):
    model = Post
    template_name = "oscar_blog/post_detail.html"
    context_object_name = "post"
    slug_field = "slug"
    more_posts = 3

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("category", "byline", "author")
            .prefetch_related("tags")
        )

    def get_more_posts(self):
        """Other published articles: those of the same category first."""
        others = (
            Post.objects.published().newest_first().exclude(pk=self.object.pk).select_related("category")
        )
        found = []
        if self.object.category_id:
            found = list(others.filter(category_id=self.object.category_id)[: self.more_posts])
        rest = others.exclude(pk__in=[post.pk for post in found])
        return found + list(rest[: self.more_posts - len(found)])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["related_products"] = self.object.related_products.all()
        context["more_posts"] = self.get_more_posts()
        return context
