from django.urls import path
from django.utils.translation import gettext_lazy as _
from oscar.core.application import OscarDashboardConfig
from oscar.core.loading import get_class


class BlogDashboardConfig(OscarDashboardConfig):
    label = "blog_dashboard"
    name = "oscar_blog.dashboard"
    verbose_name = _("Blog dashboard")

    default_permissions = [
        "is_staff",
    ]

    def configure_permissions(self):
        DashboardPermission = get_class("dashboard.permissions", "DashboardPermission")

        self.permissions_map = {
            "blog-post-list": DashboardPermission.get("oscar_blog", "view_post"),
            "blog-post-create": DashboardPermission.get("oscar_blog", "view_post", "add_post"),
            "blog-post-update": DashboardPermission.get("oscar_blog", "view_post", "change_post"),
            "blog-post-delete": DashboardPermission.get("oscar_blog", "view_post", "delete_post"),
        }
        for name, model in (("category", "category"), ("author", "author")):
            view = f"view_{model}"
            self.permissions_map[f"blog-{name}-list"] = DashboardPermission.get("oscar_blog", view)
            for action, permission in (
                ("create", "add"),
                ("update", "change"),
                ("delete", "delete"),
            ):
                self.permissions_map[f"blog-{name}-{action}"] = DashboardPermission.get(
                    "oscar_blog", view, f"{permission}_{model}"
                )

    # pylint: disable=attribute-defined-outside-init
    def ready(self):
        self.list_view = get_class("oscar_blog.dashboard.views", "PostListView")
        self.create_view = get_class("oscar_blog.dashboard.views", "PostCreateView")
        self.update_view = get_class("oscar_blog.dashboard.views", "PostUpdateView")
        self.delete_view = get_class("oscar_blog.dashboard.views", "PostDeleteView")
        self.term_views = {
            (name, action): get_class("oscar_blog.dashboard.views", f"{name.title()}{suffix}View")
            for name in ("category", "author")
            for action, suffix in (
                ("list", "List"),
                ("create", "Create"),
                ("update", "Update"),
                ("delete", "Delete"),
            )
        }
        self.configure_permissions()

    def get_urls(self):
        urls = [
            path("", self.list_view.as_view(), name="blog-post-list"),
            path("create/", self.create_view.as_view(), name="blog-post-create"),
            path("update/<int:pk>/", self.update_view.as_view(), name="blog-post-update"),
            path("delete/<int:pk>/", self.delete_view.as_view(), name="blog-post-delete"),
        ]
        for name, plural in (("category", "categories"), ("author", "authors")):
            for action, route in (
                ("list", ""),
                ("create", "create/"),
                ("update", "update/<int:pk>/"),
                ("delete", "delete/<int:pk>/"),
            ):
                view = self.term_views[(name, action)]
                urls.append(path(f"{plural}/{route}", view.as_view(), name=f"blog-{name}-{action}"))
        return self.post_process_urls(urls)
