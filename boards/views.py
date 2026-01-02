from datetime import date
from django.shortcuts import get_object_or_404, render, redirect
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.template.loader import render_to_string  # Importante
from .models import Board, Task, Column, Project


@login_required
def home_redirect(request):
    first = Board.objects.order_by("id").first()
    if not first:
        return redirect("boards_list")
    return redirect("board_detail", board_id=first.id)


@login_required
def boards_list(request):
    boards = Board.objects.select_related("project").order_by("-id")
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
def create_board(request):
    name = (request.POST.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "Nome do board é obrigatório"}, status=400)

    project = Project.objects.first()
    if not project:
        project = Project.objects.create(name="Meu Workspace")

    board = Board.objects.create(project=project, name=name)

    Column.objects.create(board=board, title="A Fazer", position=0)
    Column.objects.create(board=board, title="Em Progresso", position=1)
    Column.objects.create(board=board, title="Concluído", position=2)

    return JsonResponse({"url": reverse("board_detail", args=[board.id])})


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
    description = (request.POST.get("description") or "").strip()
    color = (request.POST.get("color") or "WHITE").strip()
    priority = (request.POST.get("priority") or "MED").strip()
    due_date_str = (request.POST.get("due_date") or "").strip()

    if not title:
        return HttpResponse("Título obrigatório", status=400)

    column = Column.objects.get(id=column_id)

    due_date_val = None
    if due_date_str:
        try:
            y, m, d = due_date_str.split("-")
            due_date_val = date(int(y), int(m), int(d))
        except Exception:
            pass

    last_pos = column.tasks.order_by("-position").values_list("position", flat=True).first()
    next_pos = (last_pos + 1) if last_pos is not None else 0

    task = Task.objects.create(
        column=column,
        title=title,
        description=description,
        due_date=due_date_val,
        position=next_pos,
        priority=priority,
        color=color
    )

    # --- NOVO DESIGN SYSTEM DE CORES ---
    # Adicionamos border-l-4 (borda esquerda grossa) e cores mais fortes na borda
    color_classes = {
        "WHITE": "bg-white border-slate-200 border-l-4 border-l-slate-300",
        "BLUE": "bg-blue-50/50 border-blue-100 border-l-4 border-l-blue-400",
        "GREEN": "bg-emerald-50/50 border-emerald-100 border-l-4 border-l-emerald-400",
        "YELLOW": "bg-amber-50/50 border-amber-100 border-l-4 border-l-amber-400",
        "PURPLE": "bg-purple-50/50 border-purple-100 border-l-4 border-l-purple-400",
        "PINK": "bg-rose-50/50 border-rose-100 border-l-4 border-l-rose-400",
    }
    bg_class = color_classes.get(color, color_classes ["WHITE"])

    html = render_to_string('card_template.html', {'task': task, 'bg': bg_class}, request=request)
    return HttpResponse(html, status=201)


@login_required
def task_detail_json(request, task_id: int):
    task = get_object_or_404(Task, id=task_id)

    return JsonResponse({
        "id": task.id,
        "title": task.title,
        "description": task.description or "",
        "priority": task.priority,
        "color": task.color,
        "due_date": task.due_date.isoformat() if task.due_date else "",
    })


@login_required
@require_POST
def update_task_fields(request):
    task_id = request.POST.get("task_id")
    title = (request.POST.get("title") or "").strip()
    description = (request.POST.get("description") or "").strip()
    priority = (request.POST.get("priority") or "").strip()
    color = (request.POST.get("color") or "").strip()
    due_date_str = (request.POST.get("due_date") or "").strip()

    if not task_id or not title:
        return HttpResponse("Dados inválidos", status=400)

    task = get_object_or_404(Task, id=task_id)

    if priority in dict(Task.Priority.choices):
        task.priority = priority

    if color in dict(Task.Color.choices):
        task.color = color

    due_date_val = None
    if due_date_str:
        try:
            y, m, d = due_date_str.split("-")
            due_date_val = date(int(y), int(m), int(d))
        except Exception:
            pass

    if not due_date_str:
        task.due_date = None
    else:
        task.due_date = due_date_val

    task.title = title
    task.description = description
    task.save()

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
    if not board_id or not title:
        return HttpResponse("Erro", status=400)

    board = get_object_or_404(Board, id=board_id)
    last_pos = board.columns.order_by("-position").values_list("position", flat=True).first()
    next_pos = (last_pos + 1) if last_pos is not None else 0

    col = Column.objects.create(board=board, title=title, position=next_pos)

    # HTML da coluna atualizado para ter fundo mais escuro (slate-100)
    html = f"""
    <section class="w-80 shrink-0 rounded-2xl bg-slate-100 border border-slate-200 shadow-inner overflow-hidden group/col"
      data-column-wrapper="{col.id}">
      <div class="px-4 pt-4 pb-3 bg-transparent border-b border-slate-200">
        <div class="flex items-start justify-between gap-2">
          <div class="flex-1 min-w-0">
             <h2 class="font-bold text-slate-800 cursor-text truncate text-base"
                onclick="editColumnTitle(this, {col.id})"
                title="Clique para editar">{col.title}</h2>
             <p class="text-xs text-slate-500 mt-0.5 font-medium">0 tarefa(s)</p>
          </div>
          <button type="button"
            class="text-slate-400 hover:text-red-600 opacity-0 group-hover/col:opacity-100 transition p-1"
            onclick="deleteColumn({col.id})"
            title="Excluir coluna">
            ✕
          </button>
        </div>

        <button
          type="button"
          class="mt-3 w-full rounded-xl bg-white text-slate-700 hover:bg-slate-50 border border-slate-200 text-sm py-2.5 transition flex items-center justify-center gap-2 shadow-sm"
          onclick="openCreateTaskModal({col.id})"
        >
          <span class="font-bold text-lg leading-none">+</span> Nova tarefa
        </button>
      </div>

      <div
        id="column-{col.id}"
        class="kanban-column space-y-3 p-3 overflow-y-auto"
        data-column-id="{col.id}"
      >
        <div class="empty-text text-sm text-slate-400 border-2 border-dashed border-slate-200 rounded-xl p-3 text-center">
          Solte tarefas aqui ✨
        </div>
      </div>
    </section>
    """
    return HttpResponse(html, status=201)


@login_required
@require_POST
def rename_column(request):
    column_id = request.POST.get("column_id")
    title = (request.POST.get("title") or "").strip()
    if not column_id or not title: return HttpResponse("Erro", status=400)
    col = get_object_or_404(Column, id=column_id)
    col.title = title
    col.save(update_fields=["title"])
    return HttpResponse(status=200)


@login_required
@require_POST
def delete_column(request):
    column_id = request.POST.get("column_id")
    if not column_id: return HttpResponse("Erro", status=400)
    Column.objects.filter(id=column_id).delete()
    return HttpResponse(status=200)