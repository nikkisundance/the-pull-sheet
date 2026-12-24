from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from cards.models import NewsPost, Set


class Command(BaseCommand):
    help = (
        'Create or update a news post from a text file. The file is a small header '
        'block followed by a blank line and then the post body (paragraphs separated '
        'by a blank line):\n\n'
        'Title: 2026 Topps Stadium Club Football Returns After 18 Years\n'
        'Summary: One-sentence summary shown in the news list and as the meta description.\n'
        'Related-Set: 595\n'
        'Published: 2026-12-23\n'
        '\n'
        'First paragraph of the body.\n'
        '\n'
        'Second paragraph.\n\n'
        'Related-Set (optional) is a Set pk. Published (optional) is a date; defaults '
        'to now. Re-running against the same title updates that post in place rather '
        'than creating a duplicate.'
    )

    def add_arguments(self, parser):
        parser.add_argument('post_file', help='Path to the news post text file')
        parser.add_argument(
            '--unpublished', action='store_true',
            help='Save as a draft (is_published=False) instead of publishing immediately',
        )
        parser.add_argument('--dry-run', action='store_true', help='Report what would be saved without saving')

    def handle(self, *args, **options):
        with open(options['post_file'], encoding='utf-8') as f:
            raw = f.read()

        header_text, _, body = raw.partition('\n\n')
        headers = {}
        for line in header_text.splitlines():
            if ':' not in line:
                raise CommandError(f'Malformed header line (expected "Key: value"): {line!r}')
            key, _, value = line.partition(':')
            headers[key.strip().lower()] = value.strip()

        title = headers.get('title')
        summary = headers.get('summary')
        body = body.strip()
        if not title or not summary or not body:
            raise CommandError('File must include a Title, a Summary, and a non-empty body')

        related_set = None
        related_set_pk = headers.get('related-set')
        if related_set_pk:
            try:
                related_set = Set.objects.get(pk=int(related_set_pk))
            except (ValueError, Set.DoesNotExist):
                raise CommandError(f'No Set with pk={related_set_pk!r}')

        published_at = timezone.now()
        published_date = headers.get('published')
        if published_date:
            try:
                published_at = timezone.make_aware(datetime.strptime(published_date, '%Y-%m-%d'))
            except ValueError:
                raise CommandError(f'Published date must be YYYY-MM-DD, got {published_date!r}')

        defaults = {
            'summary': summary,
            'body': body,
            'related_set': related_set,
            'published_at': published_at,
            'is_published': not options['unpublished'],
        }

        if options['dry_run']:
            self.stdout.write(self.style.WARNING(f'Dry run — would save "{title}":'))
            for key, value in defaults.items():
                self.stdout.write(f'  {key}: {value}')
            return

        post, created = NewsPost.objects.update_or_create(title=title, defaults=defaults)
        verb = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f'{verb}: {post} -> {post.get_absolute_url()}'))
