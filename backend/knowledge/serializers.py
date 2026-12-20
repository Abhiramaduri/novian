from pyexpat import model
from unicodedata import category
from rest_framework import serializers
from .models import KnowledgeCategory,KnowledgeArticle,TicketArticleLink,KnowledgeChunk

class KnowledgeCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model=KnowledgeCategory
        fields=(
            'id','name','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )

class KnowledgeArticleSerializer(serializers.ModelSerializer):
    category_name=serializers.CharField(source='category.name',read_only=True)
    author_name=serializers.CharField(source='author.full_name',read_only=True)
    class Meta:
        model=KnowledgeArticle
        fields=(
            'id','category','category_name','author','author_name','title',
            'body','draft_title','draft_body','status','visibility',
            'published_at','view_count','created_at','updated_at'
        )
        read_only_fields=fields

class KnowledgeArticleCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model=KnowledgeArticle
        fields=(
            'category','title','body','draft_title','draft_body',
            'visibility'
        )
class TicketArticleLinkSerializer(serializers.ModelSerializer):
    article_title=serializers.CharField(source='article.title',read_only=True)
    linked_by_name=serializers.CharField(source='linked_by.full_name',read_only=True)

    class Meta:
        model=TicketArticleLink
        fields=(
            'id','ticket','article','article_title','linked_by','linked_by_name',
            'created_at','updated_at'
        )
        read_only_fields=fields

class KnowledgeChunkSerializer(serializers.ModelSerializer):
    article_name=serializers.CharField(source='article.title',read_only=True)

    class Meta:
        model=KnowledgeChunk
        fields=(
            'id','article','article_name','chunk_index','content','embedding','content_hash',
            'model'
        )
        read_only_fields=fields