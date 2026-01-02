from datetime import date

from django.shortcuts import get_object_or_404, render, redirect
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.contrib.auth.decorators import login_required

from .models import Board, Task, Column


@login_required
def home_redirect(request):
    first = Board.objects.order_by("id").first()
    if not first:
        return HttpResponse("Nenhum board criado ainda. Crie um pelo /admin.", status=200)
    return redirect("board_detail", board_id=first.id)


@login_required
def boards_list(request):
    boards = Board.objects.select_related("project").order_by("project__name", "name")
    return render(request, "boards/boards_list.html", {"boards": boards})


@login_required
def board_detail(request, board_id: int):
    board = get_object_or_404(
        Board.objects.prefetch_related("columns__tasks"),
        id=board_id
    )
    return render(request, "boards/board_detail.html", {"board": board})


@login_required
@require_POST
def update_task_position(request):
    task_id = request.POST.get("task_id")
    new_column_id = request.POST.get("column_id")
    new_position = int(request.POST.get("new_position", "0"))

    task = Task.objects.select_related("column").get(id=task_id)
    target_column = Column.objects.get(id=new_column_id)

    old_column = task.column

    with transaction.atomic():
        if task.column_id != target_column.id:
            task.column = target_column
            task.save(update_fields=["column"])

        tasks_target = list(
            target_column.tasks.exclude(id=task.id).order_by("position", "created_at")
        )
        tasks_target.insert(new_position, task)

        changed_target = []
        for idx, t in enumerate(tasks_target):
            if t.position != idx:
                t.position = idx
                changed_target.append(t)

        if changed_target:
            Task.objects.bulk_update(changed_target, ["position"])

        if old_column.id != target_column.id:
            tasks_old = list(old_column.tasks.order_by("position", "created_at"))
            changed_old = []
            for idx, t in enumerate(tasks_old):
                if t.position != idx:
                    t.position = idx
                    changed_old.append(t)

            if changed_old:
                Task.objects.bulk_update(changed_old, ["position"])

    return HttpResponse(status=200)


@login_required
@require_POST
def create_task(request):
    column_id = request.POST.get("column_id")
    title = (request.POST.get("title") or "").strip()
    if not title:
        return HttpResponse("Título obrigatório", status=400)

    column = Column.objects.get(id=column_id)

    last_pos = column.tasks.order_by("-position").values_list("position", flat=True).first()
    next_pos = (last_pos + 1) if last_pos is not None else 0

    task = Task.objects.create(
        column=column,
        title=title,
        position=next_pos,
        priority=Task.Priority.MED,
    )

    # Card mais “premium”
    html = f"""
    <article data-task-id="{task.id}"
      class="task-card group bg-white rounded-xl shadow-sm p-4 border border-slate-200/70 hover:border-slate-300 hover:shadow-md transition cursor-pointer select-none">
      <div class="flex items-start justify-between gap-3">
        <p class="task-title font-semibold text-slate-900 leading-snug">{task.title}</p>
        <div class="flex items-center gap-2">
          <button type="button"
            class="task-delete text-xs px-2 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700"
            title="Excluir">🗑️</button>

          <span class="priority-badge text-xs px-2 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200">
            Média
          </span>
        </div>
      </div>

      <p class="task-desc text-sm text-slate-600 mt-2 hidden"></p>
      <p class="task-due text-xs text-slate-500 mt-3 hidden"></p>
    </article>
    """
    return HttpResponse(html, status=201)


@login_required
def task_detail_json(request, task_id: int):
    task = get_object_or_404(Task, id=task_id)

    return JsonResponse({
        "id": task.id,
        "title": task.title,
        "description": task.description or "",
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else "",
    })


@login_required
@require_POST
def update_task_fields(request):
    task_id = request.POST.get("task_id")
    title = (request.POST.get("title") or "").strip()
    description = (request.POST.get("description") or "").strip()
    priority = (request.POST.get("priority") or "").strip()
    due_date_str = (request.POST.get("due_date") or "").strip()

    if not task_id:
        return HttpResponse("task_id obrigatório", status=400)
    if not title:
        return HttpResponse("Título obrigatório", status=400)

    valid_priorities = {c[0] for c in Task.Priority.choices}
    if priority and priority not in valid_priorities:
        return HttpResponse("Prioridade inválida", status=400)

    due_date_val = None
    if due_date_str:
        try:
            y, m, d = due_date_str.split("-")
            due_date_val = date(int(y), int(m), int(d))
        except Exception:
            return HttpResponse("Data inválida (use YYYY-MM-DD)", status=400)

    task = get_object_or_404(Task, id=task_id)

    if not priority:
        priority = task.priority

    task.title = title
    task.description = description
    task.priority = priority
    task.due_date = due_date_val
    task.save(update_fields=["title", "description", "priority", "due_date"])

    return HttpResponse(status=200)


@login_required
@require_POST
def delete_task(request):
    task_id = request.POST.get("task_id")
    if not task_id:
        return HttpResponse("task_id obrigatório", status=400)

    Task.objects.filter(id=task_id).delete()
    return HttpResponse(status=200)


@login_required
@require_POST
def create_column(request):
    board_id = request.POST.get("board_id")
    title = (request.POST.get("title") or "").strip()
    if not board_id:
        return HttpResponse("board_id obrigatório", status=400)
    if not title:
        return HttpResponse("Título obrigatório", status=400)

    board = get_object_or_404(Board, id=board_id)

    has_position = hasattr(Column, "position")
    if has_position:
        last_pos = board.columns.order_by("-position").values_list("position", flat=True).first()
        next_pos = (last_pos + 1) if last_pos is not None else 0
        col = Column.objects.create(board=board, title=title, position=next_pos)
    else:
        col = Column.objects.create(board=board, title=title)

    html = f"""
    <section class="w-80 shrink-0 rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden"
      data-column-wrapper="{col.id}">
      <div class="px-4 pt-4 pb-3 bg-gradient-to-b from-slate-50 to-white border-b border-slate-200">
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="font-semibold text-slate-900">{col.title}</h2>
            <p class="text-xs text-slate-500 mt-1">0 tarefa(s)</p>
          </div>
        </div>

        <button
          type="button"
          class="mt-3 w-full rounded-xl bg-slate-900 text-white hover:bg-slate-800 text-sm py-2.5 transition"
          onclick="createTask({col.id})"
        >
          + Nova tarefa
        </button>
      </div>

      <div
        id="column-{col.id}"
        class="kanban-column space-y-3 p-4 min-h-[60px]"
        data-column-id="{col.id}"
      >
        <div class="empty-text text-sm text-slate-500 border border-dashed border-slate-300 rounded-xl p-3 text-center">
          Solte tarefas aqui ✨
        </div>
      </div>
    </section>
    """
    return HttpResponse(html, status=201)
