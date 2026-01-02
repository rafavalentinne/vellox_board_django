from django.urls import path
from .views import (
    home_redirect, boards_list, board_detail, update_task_position, create_task,
    task_detail_json, update_task_fields, delete_task, create_column,
    rename_column, delete_column, create_board
    # REMOVA: , add_comment
)

urlpatterns = [
    path("", home_redirect, name="home"),
    path("boards/", boards_list, name="boards_list"),
    path("boards/<int:board_id>/", board_detail, name="board_detail"),
    path("api/update-task/", update_task_position, name="update_task_position"),
    path("api/create-task/", create_task, name="create_task"),
    path("api/task/<int:task_id>/", task_detail_json, name="task_detail_json"),
    path("api/task/update/", update_task_fields, name="update_task_fields"),
    path("api/delete-task/", delete_task, name="delete_task"),
    path("api/create-column/", create_column, name="create_column"),
    path("api/rename-column/", rename_column, name="rename_column"),
    path("api/delete-column/", delete_column, name="delete_column"),
    path("api/create-board/", create_board, name="create_board"),

    # REMOVA A LINHA ABAIXO se estiver lá:
    # path("api/add-comment/", add_comment, name="add_comment"),
]