from datetime import date
from django.shortcuts import get_object_or_404, render, redirect
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.template.loader import render_to_string
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import Board, Task, Column, Project, Message, Comment

User = get_user_model()


@login_required
def home_redirect(request):
    # Agora a Home é a Dashboard, então redireciona direto para a lista
    return redirect("boards_list")


@login_required
def boards_list(request):
    # SEGURANÇA: Só mostra boards onde o usuário é membro
    boards = Board.objects.filter(members=request.user).select_related("project").order_by("-id")
    return render(request, "boards/boards_list.html", {"boards": boards})


@login_required
def board_detail(request, board_id: int):
    # Carrega o board com todas as relações necessárias para performance
    board = get_object_or_404(
        Board.objects.prefetch_related("columns__tasks__assignees", "members"),
        id=board_id
    )

    # SEGURANÇA: Se o usuário não for membro, manda de volta para a Home
    if request.user not in board.members.all():
        return redirect("boards_list")

    users = User.objects.all()

    # Carrega mensagens do chat
    messages = board.messages.select_related('author').all()

    return render(request, "boards/board_detail.html", {
        "board": board,
        "users": users,
        "chat_messages": messages
    })


@login_required
@require_POST
def create_board(request):
    name = (request.POST.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "Nome obrigatório"}, status=400)

    project = Project.objects.first()
    if not project:
        project = Project.objects.create(name="Meu Workspace")

    board = Board.objects.create(project=project, name=name)

    # IMPORTANTE: Adiciona quem criou como membro automaticamente
    board.members.add(request.user)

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

        tasks_target = list(target_column.tasks.exclude(id=task.id).order_by("position", "created_at"))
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
    assignee_ids = request.POST.getlist("assignees")

    if not title: return HttpResponse("Título obrigatório", status=400)

    column = Column.objects.get(id=column_id)
    due_date_val = None
    if due_date_str:
        try:
            y, m, d = due_date_str.split("-")
            due_date_val = date(int(y), int(m), int(d))
        except:
            pass

    last_pos = column.tasks.order_by("-position").values_list("position", flat=True).first()
    next_pos = (last_pos + 1) if last_pos is not None else 0

    task = Task.objects.create(
        column=column, title=title, description=description,
        due_date=due_date_val, position=next_pos, priority=priority, color=color
    )

    if assignee_ids:
        task.assignees.set(assignee_ids)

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
    assignees = list(task.assignees.values_list('id', flat=True))

    # Carrega comentários e serializa
    comments = task.comments.select_related('author').order_by('created_at')
    comments_data = []
    for c in comments:
        comments_data.append({
            "id": c.id,
            "author": c.author.username,
            "initial": c.author.username [:2].upper(),
            "content": c.content,
            "created_at": c.created_at.strftime("%d/%m %H:%M")
        })

    return JsonResponse({
        "id": task.id,
        "title": task.title,
        "description": task.description or "",
        "priority": task.priority,
        "color": task.color,
        "due_date": task.due_date.isoformat() if task.due_date else "",
        "assignees": assignees,
        "comments": comments_data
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
    assignee_ids = request.POST.getlist("assignees")

    if not task_id or not title: return HttpResponse("Dados inválidos", status=400)

    task = get_object_or_404(Task, id=task_id)

    if priority in dict(Task.Priority.choices): task.priority = priority
    if color in dict(Task.Color.choices): task.color = color

    due_date_val = None
    if due_date_str:
        try:
            y, m, d = due_date_str.split("-")
            due_date_val = date(int(y), int(m), int(d))
        except:
            pass

    task.due_date = due_date_val if due_date_str else None
    task.title = title
    task.description = description
    task.save()
    task.assignees.set(assignee_ids)

    return HttpResponse(status=200)


@login_required
@require_POST
def delete_task(request):
    task_id = request.POST.get("task_id")
    if not task_id: return HttpResponse("Erro", status=400)
    Task.objects.filter(id=task_id).delete()
    return HttpResponse(status=200)


@login_required
@require_POST
def create_column(request):
    board_id = request.POST.get("board_id")
    title = (request.POST.get("title") or "").strip()
    if not board_id or not title: return HttpResponse("Erro", status=400)
    board = get_object_or_404(Board, id=board_id)
    last_pos = board.columns.order_by("-position").values_list("position", flat=True).first()
    next_pos = (last_pos + 1) if last_pos is not None else 0
    col = Column.objects.create(board=board, title=title, position=next_pos)
    html = f"""
    <section class="w-80 shrink-0 rounded-2xl bg-slate-100/80 border border-slate-200/60 shadow-inner overflow-hidden group/col" data-column-wrapper="{col.id}">
      <div class="px-4 pt-4 pb-3 bg-transparent border-b border-slate-200/50">
        <div class="flex items-start justify-between gap-2">
          <div class="flex-1 min-w-0">
             <h2 class="font-bold text-slate-800 cursor-text truncate text-base" onclick="editColumnTitle(this, {col.id})">{col.title}</h2>
             <p class="text-xs text-slate-500 mt-0.5 font-medium">0 tarefa(s)</p>
          </div>
          <button type="button" class="text-slate-400 hover:text-red-600 opacity-0 group-hover/col:opacity-100 transition p-1" onclick="deleteColumn({col.id})">✕</button>
        </div>
        <button type="button" class="mt-3 w-full rounded-xl bg-white text-slate-700 hover:bg-slate-50 border border-slate-200/80 text-sm py-2.5 transition flex items-center justify-center gap-2 shadow-sm" onclick="openCreateTaskModal({col.id})"><span class="font-bold text-lg leading-none text-slate-400">+</span> Nova tarefa</button>
      </div>
      <div id="column-{col.id}" class="kanban-column space-y-3 p-3 overflow-y-auto" data-column-id="{col.id}">
        <div class="empty-text text-sm text-slate-400 border-2 border-dashed border-slate-200 rounded-xl p-3 text-center">Solte tarefas aqui ✨</div>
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


# --- API DE CHAT ---
@login_required
@require_POST
def send_message(request):
    board_id = request.POST.get("board_id")
    content = (request.POST.get("content") or "").strip()

    if not board_id or not content:
        return JsonResponse({"error": "Dados inválidos"}, status=400)

    board = get_object_or_404(Board, id=board_id)
    msg = Message.objects.create(board=board, author=request.user, content=content)

    return JsonResponse({
        "username": msg.author.username,
        "content": msg.content,
        "time": msg.created_at.strftime("%H:%M"),
        "is_me": True
    })


# --- API DE COMENTÁRIOS ---
@login_required
@require_POST
def add_comment(request):
    task_id = request.POST.get("task_id")
    content = (request.POST.get("content") or "").strip()

    if not task_id or not content:
        return JsonResponse({"error": "Dados inválidos"}, status=400)

    task = get_object_or_404(Task, id=task_id)
    comment = Comment.objects.create(task=task, author=request.user, content=content)

    return JsonResponse({
        "id": comment.id,
        "author": comment.author.username,
        "initial": comment.author.username [:2].upper(),
        "content": comment.content,
        "created_at": comment.created_at.strftime("%d/%m %H:%M")
    })


# --- API DE MEMBROS ---
@login_required
@require_POST
def add_member(request):
    board_id = request.POST.get("board_id")
    email_or_username = (request.POST.get("email") or "").strip()

    if not board_id or not email_or_username:
        return JsonResponse({"error": "Preencha o campo"}, status=400)

    board = get_object_or_404(Board, id=board_id)

    try:
        user = User.objects.get(Q(username=email_or_username) | Q(email=email_or_username))
    except User.DoesNotExist:
        return JsonResponse({"error": "Usuário não encontrado."}, status=404)

    board.members.add(user)

    return JsonResponse({
        "id": user.id,
        "username": user.username,
        "initial": user.username [:2].upper()
    })


@login_required
@require_POST
def remove_member(request):
    board_id = request.POST.get("board_id")
    user_id = request.POST.get("user_id")

    if not board_id or not user_id:
        return JsonResponse({"error": "Erro de dados"}, status=400)

    board = get_object_or_404(Board, id=board_id)
    user_to_remove = get_object_or_404(User, id=user_id)
    board.members.remove(user_to_remove)

    return JsonResponse({"status": "ok"})