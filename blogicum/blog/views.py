from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post

User = get_user_model()
POSTS_PER_PAGE = 10


def publication_conditions():
    return Q(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def get_visible_post(user, post_id):
    conditions = publication_conditions()
    if user.is_authenticated:
        conditions |= Q(author=user)

    posts = Post.objects.select_related('author', 'category', 'location')
    return get_object_or_404(posts.filter(conditions), pk=post_id)


def paginate_posts(request, posts):
    posts = (
        posts.select_related('author', 'category', 'location')
        .annotate(comment_count=Count('comments'))
        .order_by('-pub_date', '-id')
    )
    paginator = Paginator(posts, POSTS_PER_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    posts = Post.objects.filter(publication_conditions())
    context = {'page_obj': paginate_posts(request, posts)}
    return render(request, 'blog/index.html', context)


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = category.posts.filter(publication_conditions())
    context = {
        'category': category,
        'page_obj': paginate_posts(request, posts),
    }
    return render(request, 'blog/category.html', context)


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = Post.objects.filter(author=profile_user)

    if request.user != profile_user:
        posts = posts.filter(publication_conditions())

    context = {
        'profile': profile_user,
        'page_obj': paginate_posts(request, posts),
    }
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            return redirect('blog:profile', username=user.username)
    else:
        form = ProfileForm(instance=request.user)

    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = PostForm()

    return render(request, 'blog/create.html', {'form': form})


def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.pk)

    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post.pk)
    else:
        form = PostForm(instance=post)

    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.pk)

    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)

    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


def render_post_detail(request, post, form):
    context = {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    }
    return render(request, 'blog/detail.html', context)


def post_detail(request, post_id):
    post = get_visible_post(request.user, post_id)
    return render_post_detail(request, post, CommentForm())


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_visible_post(request.user, post_id)
    form = CommentForm(request.POST)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post.pk)

    return render_post_detail(request, post, form)


@login_required
def edit_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)

    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post.pk)

    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post.pk)
    else:
        form = CommentForm(instance=comment)

    context = {'comment': comment, 'form': form}
    return render(request, 'blog/comment.html', context)


@login_required
def delete_comment(request, post_id, comment_id):
    post = get_visible_post(request.user, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)

    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post.pk)

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post.pk)

    return render(request, 'blog/comment.html', {'comment': comment})
