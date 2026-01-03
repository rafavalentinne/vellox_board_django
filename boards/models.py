from django.db import models
from django.conf import settings


class Project(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Board(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='boards')
    name = models.CharField(max_length=100)

    # --- NOVO CAMPO PARA O SISTEMA DE CONVITES ---
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='joined_boards',
        blank=True
    )

    def __str__(self):
        return self.name


class Column(models.Model):
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name='columns')
    title = models.CharField(max_length=50)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['position']

    def __str__(self):
        return self.title


class Task(models.Model):
    class Priority(models.TextChoices):
        LOW = 'LOW', 'Baixa'
        MED = 'MED', 'Média'
        HIGH = 'HIGH', 'Alta'

    class Color(models.TextChoices):
        WHITE = 'WHITE', 'Branco'
        BLUE = 'BLUE', 'Azul'
        GREEN = 'GREEN', 'Verde'
        YELLOW = 'YELLOW', 'Amarelo'
        PURPLE = 'PURPLE', 'Roxo'
        PINK = 'PINK', 'Rosa'

    column = models.ForeignKey(Column, on_delete=models.CASCADE, related_name='tasks')

    # Membros da tarefa (Muitos usuários para muitas tarefas)
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='tasks',
        blank=True
    )

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    priority = models.CharField(
        max_length=4,
        choices=Priority.choices,
        default=Priority.MED
    )
    color = models.CharField(
        max_length=10,
        choices=Color.choices,
        default=Color.WHITE
    )

    due_date = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position']

    def __str__(self):
        return self.title


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username} on {self.task.title}"


class Message(models.Model):
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name='messages')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']  # Mantém a ordem cronológica

    def __str__(self):
        return f"Chat: {self.author.username} em {self.board.name}"