"""Task catalogue shared by the offline entry and the CLI. No file I/O."""
from __future__ import annotations

from dataclasses import dataclass

INTENTS = ('write', 'draft', 'adopt', 'review', 'plan', 'library', 'settle')


@dataclass(frozen=True)
class Task:
    request: str
    role: str
    docs: tuple[str, ...]
    stop: str
    input_kind: str = '请求与可用材料'
    write_scope: str = '按任务交付文本或候选'
    conditional: tuple[str, ...] = ()


TASKS = {
    'idea': Task('脑洞、书名简介、拆书', 'planner', ('premise',), '只交所求部分，拆书分开证据和推断',
                 '作者偏好、片段或书况', '仅交付文本，不自动建档', ('structure',)),
    'flavor': Task('定单书风味', 'planner', ('flavor',), '交契约或方向，未选方案不入正文',
                   '偏好、原稿或书况', '仅交付方案，获准后落盘', ('premise',)),
    'plan': Task('排纲、推卷幕、伏笔', 'planner', ('structure',), '止于指定层级，缺场面再选一法',
                 '采用事实、待还承诺与目标范围', '只交计划，不写正文', ('scene',)),
    'scene': Task('设计单场戏', 'planner', ('scene',), '只给本场选择和撤出点',
                  '当前主戏、人物与约束', '只交本场选法', ('prose',)),
    'opening': Task('首段、首章试写', 'writer', ('base', 'opening'), '按范围交文，零建档',
                    '请求或给定样文', '只交候选文本，不建档'),
    'write': Task('贴文续段', 'writer', ('base',), '接给定末尾，只交续段',
                  '所贴文本与必要上下文', '只交续段，不建档'),
    'start': Task('正式立项、三章交接', 'planner', ('start',), '按约定逐章推进，三章锁样建账',
                  '作者立项与书库骨架', '授权建档、逐章采用', ('premise', 'flavor', 'structure', 'prose', 'opening')),
    'serial': Task('在库续写、试读、收幕', 'ops', ('serial',), '比较止于候选，采用后记账，跨幕须授权',
                   '书库、已采用稿与选定候选', '先交候选，采用另需授权', ('prose', 'opening', 'structure', 'surgery')),
    'review': Task('只诊断、去 AI 腔定位', 'editor', ('edit',), '只交证据、首要问题和保留项',
                   '原稿、语境与作者保留项', '只交诊断，不替换稿', ('opening',)),
    'revision': Task('精修、合章、回写、掉追读', 'editor', ('revision',), '按授权交改稿或复盘，保留改动证据',
                     '原稿、授权、事实与邻区', '仅授权内改稿或回写', ('surgery', 'prose', 'opening', 'structure', 'collaboration')),
    'library': Task('接管、统计、导出', 'ops', ('library',), '只做指定操作，接管后不自行续写',
                    '原件、旧库与目标范围', '只做指定导入、盘点或导出', ('flavor', 'structure')),
    'collaboration': Task('多路、批量、断点恢复', 'ops', ('collaboration',), '合并候选和证据，只留一条采用线',
                          '互斥范围、依据版本与备份', '候选和证据，唯一采用者收口', ('serial', 'revision')),
}

# Legacy keys remain available to code using the public registry.
DOC_REGISTRY = {
    key: {'path': f'references/{folder}/{stem}.md', 'role': role, 'budget': budget}
    for key, folder, stem, role, budget in (
        ('premise', 'methods', 'premise', 'planner', 2000),
        ('flavor', 'methods', 'flavor', 'planner', 4200),
        ('plan', 'methods', 'structure', 'planner', 4500),
        ('scene', 'methods', 'scene', 'planner', 2400),
        ('base', 'methods', 'prose', 'writer', 2500),
        ('opening', 'methods', 'opening', 'writer', 3500),
        ('edit', 'methods', 'surgery', 'editor', 6200),
        ('start', 'flows', 'start', 'planner', 3500),
        ('serial', 'flows', 'serial', 'ops', 4400),
        ('revision', 'flows', 'revision', 'editor', 3400),
        ('production', 'flows', 'library', 'ops', 3500),
        ('dispatch', 'flows', 'collaboration', 'ops', 3000),
    )
}
DOCS = {str(d['path']).split('/')[-1][:-3]: str(d['path']) for d in DOC_REGISTRY.values()}
DOCS.update({k: str(d['path']) for k, d in DOC_REGISTRY.items()})


def entry_table() -> str:
    rows = ['| 请求 | 从这里读起 | 交付边界 |', '|---|---|---|']
    for task in TASKS.values():
        links = ' + '.join(f'[{DOCS[d].split("/")[-1][:-3]}]({DOCS[d]})' for d in task.docs)
        rows.append(f'| {task.request} | {links} | {task.stop} |')
    return '\n'.join(rows)


def route(task_id: str) -> dict:
    task = TASKS[task_id]
    forbidden = [DOCS['edit'], 'references/examples/'] if task.role in ('writer', 'planner') else []
    return {'task': task_id, 'role': task.role, 'required_docs': [DOCS[k] for k in task.docs],
            'forbidden_docs': forbidden, 'stop_after': task.stop,
            'input_kind': task.input_kind, 'write_scope': task.write_scope,
            'conditional_docs': [DOCS[k] for k in task.conditional]}


def resolve_writing_routing(stage: str, *, substage: str = '') -> dict:
    if stage == 'seed':
        return route('start')
    if substage == 'lock_pending' or stage == 'act_end':
        return route('serial')
    return route('opening' if stage == 'debut' else 'write')
