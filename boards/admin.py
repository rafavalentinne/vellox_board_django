from django.contrib import admin
from .models import Project, Board, Column, Task

admin.site.register(Project)
admin.site.register(Board)
admin.site.register(Column)
admin.site.register(Task)
