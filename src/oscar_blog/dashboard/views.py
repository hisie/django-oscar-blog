from django import forms
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import generic
from oscar.core.loading import get_classes

from oscar_blog.models import Author, Category, Post

PostSearchForm, PostUpdateForm, CategoryForm, AuthorForm = get_classes(
    "oscar_blog.dashboard.forms",
    ("PostSearchForm", "PostUpdateForm", "CategoryForm", "AuthorForm"),
)


class PostListView(generic.ListView):
    template_name = "oscar/dashboard/blog/index.html"
    model = Post
    form_class = PostSearchForm
    paginate_by = settings.OSCAR_DASHBOARD_ITEMS_PER_PAGE
    desc_template = "%(main_filter)s%(title_filter)s%(status_filter)s"

    def get_queryset(self):
        # pylint: disable=attribute-defined-outside-init
        self.desc_ctx = {
            "main_filter": _("All posts"),
            "title_filter": "",
            "status_filter": "",
        }
        queryset = self.model.objects.all().order_by("-date_created")

        # pylint: disable=attribute-defined-outside-init
        self.form = self.form_class(self.request.GET)
        if not self.form.is_valid():
            return queryset

        data = self.form.cleaned_data

        if data["title"]:
            queryset = queryset.filter(title__icontains=data["title"])
            self.desc_ctx["title_filter"] = _(" with title containing '%s'") % data["title"]

        if data["status"]:
            queryset = queryset.filter(status=data["status"])
            self.desc_ctx["status_filter"] = _(" with status '%s'") % data["status"]

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        context["queryset_description"] = self.desc_template % self.desc_ctx
        return context


class PostCreateUpdateMixin:
    template_name = "oscar/dashboard/blog/update.html"
    model = Post
    form_class = PostUpdateForm
    context_object_name = "post"

    def get_success_url(self):
        messages.success(self.request, _("Post '%s' saved") % self.object.title)
        return reverse("dashboard:blog-post-list")


class PostCreateView(PostCreateUpdateMixin, generic.CreateView):
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = _("Create new post")
        return ctx

    def form_valid(self, form):
        post = form.save(commit=False)
        if post.author_id is None and self.request.user.is_authenticated:
            post.author = self.request.user
        post.save()
        form.save_m2m()
        self.object = post
        return HttpResponseRedirect(self.get_success_url())


class PostUpdateView(PostCreateUpdateMixin, generic.UpdateView):
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = self.object.title
        return ctx


class PostDeleteView(generic.DeleteView):
    template_name = "oscar/dashboard/blog/delete.html"
    model = Post

    def get_success_url(self):
        messages.success(self.request, _("Deleted post '%s'") % self.object.title)
        return reverse("dashboard:blog-post-list")


class TermMixin:
    """Categories and author signatures: the same plain list, form and delete
    pages, told apart by these names."""

    model = None
    url_prefix = ""
    heading = ""

    def list_url(self):
        return reverse(f"dashboard:{self.url_prefix}-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            heading=self.heading,
            list_url=self.list_url(),
            create_url_name=f"dashboard:{self.url_prefix}-create",
            update_url_name=f"dashboard:{self.url_prefix}-update",
            delete_url_name=f"dashboard:{self.url_prefix}-delete",
        )
        return context

    def get_success_url(self):
        messages.success(self.request, _("Saved"))
        return self.list_url()


class CategoryMixin(TermMixin):
    model = Category
    form_class = CategoryForm
    url_prefix = "blog-category"
    heading = _("Blog categories")


class AuthorMixin(TermMixin):
    model = Author
    form_class = AuthorForm
    url_prefix = "blog-author"
    heading = _("Author signatures")


class TermListView(generic.ListView):
    template_name = "oscar/dashboard/blog/term_list.html"
    context_object_name = "terms"


class TermFormView:
    template_name = "oscar/dashboard/blog/term_form.html"


class TermDeleteView(generic.DeleteView):
    template_name = "oscar/dashboard/blog/term_delete.html"
    context_object_name = "term"

    def get_success_url(self):
        messages.success(self.request, _("Deleted"))
        return self.list_url()


class CategoryListView(CategoryMixin, TermListView):
    pass


class CategoryCreateView(CategoryMixin, TermFormView, generic.CreateView):
    pass


class CategoryUpdateView(CategoryMixin, TermFormView, generic.UpdateView):
    pass


class CategoryDeleteView(CategoryMixin, TermDeleteView):
    # DeleteView's own empty form, not the mixin's model form.
    form_class = forms.Form


class AuthorListView(AuthorMixin, TermListView):
    pass


class AuthorCreateView(AuthorMixin, TermFormView, generic.CreateView):
    pass


class AuthorUpdateView(AuthorMixin, TermFormView, generic.UpdateView):
    pass


class AuthorDeleteView(AuthorMixin, TermDeleteView):
    form_class = forms.Form
