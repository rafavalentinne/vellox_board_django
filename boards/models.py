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

    # NOVAS CORES (Palette Premium)
    class Color(models.TextChoices):
        WHITE = 'WHITE', 'Branco'
        BLUE = 'BLUE', 'Azul'
        GREEN = 'GREEN', 'Verde'
        YELLOW = 'YELLOW', 'Amarelo'
        PURPLE = 'PURPLE', 'Roxo'
        PINK = 'PINK', 'Rosa'

    column = models.ForeignKey(Column, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    priority = models.CharField(
        max_length=4,
        choices=Priority.choices,
        default=Priority.MED
    )
    # Novo campo de cor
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