from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models

from core.models import TimeStampedModel, UUIDModel


class KnowledgeCategory(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class KnowledgeArticle(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        IN_REVIEW = 'IN_REVIEW', 'In Review'
        PUBLISHED = 'PUBLISHED', 'Published'
        ARCHIVED = 'ARCHIVED', 'Archived'

    class Visibility(models.TextChoices):
        ALL_EMPLOYEES = 'ALL_EMPLOYEES', 'All Employees'
        STAFF_ONLY = 'STAFF_ONLY', 'Staff Only'

    category = models.ForeignKey(
        KnowledgeCategory,
        on_delete=models.PROTECT,
        related_name='articles',
    )
    author = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='knowledge_articles',
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    draft_title = models.CharField(max_length=200, null=True, blank=True)
    draft_body = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.ALL_EMPLOYEES,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    view_count = models.PositiveIntegerField(default=0)
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['status', 'visibility'], name='kb_status_visibility_idx'),
            GinIndex(fields=['search_vector'], name='kb_search_gin_idx'),
        ]

    def __str__(self):
        return self.title


class TicketArticleLink(UUIDModel):
    ticket = models.ForeignKey(
        'tickets.Ticket',
        on_delete=models.PROTECT,
        related_name='article_links',
    )
    article = models.ForeignKey(
        KnowledgeArticle,
        on_delete=models.PROTECT,
        related_name='ticket_links',
    )
    linked_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='linked_articles',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket', 'article'],
                name='uniq_ticket_article_link',
            ),
        ]

    def __str__(self):
        return f'{self.ticket_id} <-> {self.article_id}'


class KnowledgeChunk(TimeStampedModel):
    article = models.ForeignKey(
        KnowledgeArticle,
        on_delete=models.PROTECT,
        related_name='chunks',
    )
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    # Replace with pgvector.django.VectorField(dimensions=...) when pgvector is enabled in Phase 8.
    embedding = ArrayField(models.FloatField(), null=True, blank=True)
    content_hash = models.CharField(max_length=64)
    model = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'chunk_index', 'model'],
                name='uniq_kb_chunk_article_index_model',
            ),
        ]

    def __str__(self):
        return f'{self.article_id}#{self.chunk_index}'
