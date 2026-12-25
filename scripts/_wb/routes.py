"""Single source of truth for SKILL.md task routes and role isolation. No file I/O."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    request: str
    role: str
    docs: tuple[str, ...]
    stop: str
    conditional: tuple[str, ...] = ()


DOC_META = {
    'premise': ('references/methods/premise.md', '立意与卖点'),
    'flavor': ('references/methods/flavor.md', '单书风味'),
    'structure': ('references/methods/structure.md', '故事结构'),
    'scene': ('references/methods/scene.md', '场景选法'),
    'prose': ('references/methods/prose.md', '正文写法'),
    'opening': ('references/methods/opening.md', '开篇'),
    'surgery': ('references/methods/surgery.md', '审改方法'),
    'serial': ('references/flows/serial.md', '立项与连载'),
    'revision': ('references/flows/revision.md', '修订与恢复'),
    'library': ('references/flows/library.md', '作品管理'),
}
DOCS = {k: path for k, (path, _) in DOC_META.items()}

TASKS: dict[str, Task] = {
    'idea': Task('找脑洞、起书名写简介、拆同类书', 'planner', ('premise',), '给出方向、简介或可复用的场景提示词', ('structure',)),
    'flavor': Task('定这本书的文风、眼光与对话分寸', 'planner', ('flavor',), '定出本书风味契约与破味边界', ('premise',)),
    'plan': Task('排卷幕章大纲、设计伏笔与节奏', 'planner', ('structure',), '排清读者期待、冲突变化与章纲主戏', ('scene',)),
    'scene': Task('打磨卡住的单场戏', 'planner', ('scene',), '给出本场人物选择与收笔位置', ('prose',)),
    'opening': Task('写开头、试写第一章', 'writer', ('prose', 'opening'), '写出抓人的首屏与首章正文'),
    'write': Task('贴一段正文直接接着写', 'writer', ('prose',), '顺着原动作与声线往下续写'),
    'serial': Task('正式开书、长期连载、写多版开法、收幕', 'ops', ('serial',), '建书库、按幕连写、幕末总结、卷末重整设定',
                   ('premise', 'flavor', 'structure', 'prose', 'opening')),
    'review': Task('查稿子哪里无聊或像 AI', 'editor', ('surgery',), '指出最伤问题、原句证据与必须留住的好戏', ('opening',)),
    'revision': Task('精修润色、回写早章、合章、复盘掉追读', 'editor', ('revision',), '按范围修稿、核对影响或从断点接着做',
                     ('surgery', 'prose', 'opening', 'structure')),
    'library': Task('把旧书 TXT 拆成书库、盘点字数或导出全本', 'ops', ('library',), '切分入库、统计存稿或导出纯净 TXT',
                    ('flavor', 'structure')),
}


def entry_table() -> str:
    rows = ['| 你现在要做什么 | 先读这一页 | 做到哪里 |', '|---|---|---|']
    for task in TASKS.values():
        links = ' + '.join(f'[{DOC_META[d][1]}]({DOC_META[d][0]})' for d in task.docs)
        rows.append(f'| {task.request} | {links} | {task.stop} |')
    return '\n'.join(rows)


def route(task_id: str) -> dict:
    task = TASKS[task_id]
    forbidden = [DOCS['surgery'], 'references/examples/'] if task.role in ('writer', 'planner') else []
    return {
        'task': task_id,
        'role': task.role,
        'required_docs': [DOCS[k] for k in task.docs],
        'conditional_docs': [DOCS[k] for k in task.conditional],
        'forbidden_docs': forbidden,
        'stop_after': task.stop,
    }
