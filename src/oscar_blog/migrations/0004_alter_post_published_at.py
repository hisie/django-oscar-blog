from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("oscar_blog", "0003_author_category_post_is_featured_post_meta_keywords_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="post",
            name="published_at",
            field=models.DateTimeField(
                blank=True,
                help_text="Leave empty to publish as soon as the status is Published. With a date, the post appears once it has passed.",
                null=True,
                verbose_name="published at",
            ),
        ),
    ]
