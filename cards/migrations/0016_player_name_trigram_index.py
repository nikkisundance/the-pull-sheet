from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cards', '0015_alter_setimage_image_url'),
    ]

    operations = [
        TrigramExtension(),
        migrations.AddField(
            model_name='player',
            name='name_unaccent',
            field=models.CharField(default='', editable=False, max_length=150),
            preserve_default=False,
        ),
        # unaccent() can't be used in an index expression (it's STABLE, not
        # IMMUTABLE), so name_unaccent is a real, plain column instead — kept
        # in sync by Player.save() going forward. Backfill existing rows with
        # Postgres's own unaccent() here, outside of any index definition.
        migrations.RunSQL(
            sql='UPDATE cards_player SET name_unaccent = unaccent(name);',
            reverse_sql=migrations.RunSQL.noop,
        ),
        # Raw SQL rather than AddIndex(GinIndex(OpClass(...))): that ORM
        # path wraps the whole "expression opclass" pair in one set of
        # parens, but PostgreSQL requires the opclass outside the expression's
        # own parens — (UPPER(name_unaccent)) gin_trgm_ops, not
        # (UPPER(name_unaccent) gin_trgm_ops). Expression-indexed to match the
        # UPPER(col) LIKE UPPER(%pattern%) SQL Django's icontains generates
        # on PostgreSQL, so the planner can actually use it.
        migrations.RunSQL(
            sql=(
                'CREATE INDEX player_name_unaccent_trgm_idx ON cards_player '
                'USING gin ((UPPER(name_unaccent)) gin_trgm_ops);'
            ),
            reverse_sql='DROP INDEX IF EXISTS player_name_unaccent_trgm_idx;',
        ),
    ]
