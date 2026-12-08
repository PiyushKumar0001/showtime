from itertools import batched, zip_longest

from django.apps import apps
from django.contrib.auth import get_permission_codename
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from django.db.migrations.executor import MigrationExecutor


def ordered_models():
    result = []
    def visit(model):
        if model in result:
            return
        for field in model._meta.local_concrete_fields:
            if field.is_relation and field.related_model != model:
                visit(field.related_model)
        result.append(model)
    for model in apps.get_models(include_auto_created=True):
        visit(model)
    return result


def rows(model, alias, fields):
    return model._base_manager.using(alias).order_by("pk").values_list(*fields).iterator(chunk_size=500)


def verify(models, source, target, write):
    for model in models:
        fields = [f.attname for f in model._meta.local_concrete_fields]
        count = 0
        for left, right in zip_longest(rows(model, source, fields), rows(model, target, fields)):
            if left != right:
                raise CommandError(f"Verification failed for {model._meta.label} at record {count+1}.")
            count += 1
        write(f"{model._meta.db_table}: {count} matched")


def copy_data(models, source, target, write):
    for model in models:
        if model not in (ContentType, Permission) and model._base_manager.using(target).exists():
            raise CommandError("The destination already contains data. Use a new database, or use --verify-only.")
    installed = [model._meta for model in apps.get_models()]
    known_types = {(opts.app_label, opts.model_name) for opts in installed}
    known_permissions = {
        (opts.app_label, opts.model_name, code)
        for opts in installed
        for code in ([get_permission_codename(action, opts) for action in opts.default_permissions]
                     + [name for name, _ in opts.permissions])
    }
    types = set(ContentType.objects.using(target).values_list("app_label", "model"))
    permissions = set(Permission.objects.using(target).values_list(
        "content_type__app_label", "content_type__model", "codename"))
    if types != known_types or permissions != known_permissions:
        raise CommandError("The destination permission catalogue differs from a fresh installation.")

    # Django creates these two catalogues during migrate. Preserve the source IDs.
    Permission.objects.using(target).all().delete()
    ContentType.objects.using(target).all().delete()
    for model in models:
        fields = [f.attname for f in model._meta.local_concrete_fields]
        for batch in batched(rows(model, source, fields), 300):
            objects = [model(**dict(zip(fields, record))) for record in batch]
            model._base_manager.using(target).bulk_create(objects, batch_size=300)
    verify(models, source, target, write)


class Command(BaseCommand):
    help = "Copy an offline SQLite database into a freshly migrated MySQL target and compare every row."

    def add_arguments(self, parser):
        parser.add_argument("--verify-only", action="store_true")

    def handle(self, *args, **options):
        source, target = "default", "mysql_target"
        if connections[source].vendor != "sqlite" or target not in connections:
            raise CommandError("Keep DB_ENGINE=sqlite and set MYSQL_DATABASE, MYSQL_USER and MYSQL_PASSWORD.")
        if connections[target].vendor != "mysql":
            raise CommandError("mysql_target must use the MySQL backend.")
        for alias in (source, target):
            executor = MigrationExecutor(connections[alias])
            if executor.migration_plan(executor.loader.graph.leaf_nodes()):
                raise CommandError(f"Run migrate --database={alias} first.")
        models = ordered_models()
        with transaction.atomic(using=source), transaction.atomic(using=target):
            if options["verify_only"]:
                verify(models, source, target, self.stdout.write)
            else:
                copy_data(models, source, target, self.stdout.write)
        self.stdout.write(self.style.SUCCESS("All application records and relationships match."))
