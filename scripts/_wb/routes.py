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
    'world_cast': ('references/methods/world-cast.md', '世界与群像'),
    'plot_arc': ('references/methods/plot-arc.md', '主线与容量'),
    'blueprint': ('references/methods/blueprint.md', '规划与联查'),
    'scene': ('references/methods/scene.md', '场景调度'),
    'opening': ('references/methods/opening.md', '黄金开篇'),
    'prose': ('references/methods/prose.md', '正文写法'),
    'surgery': ('references/methods/surgery.md', '实读审改'),
    'serial': ('references/flows/serial.md', '立项与连载'),
    'revision': ('references/flows/revision.md', '修订与恢复'),
    'library': ('references/flows/library.md', '作品管理'),
    'tools': ('references/flows/tools.md', '书库命令'),
}
DOCS = {k: path for k, (path, _) in DOC_META.items()}

TASKS: dict[str, Task] = {
    'idea': Task('找脑洞、定核心体验、起书名简介、拆同类书', 'planner', ('premise',), '给出核心体验方向、简介或可复用的条件提示词', ('flavor', 'world_cast')),
    'flavor': Task('定单书文风、情绪底色、主角锐度与对话分寸', 'planner', ('flavor',), '定出本书风味契约与破味边界', ('premise',)),
    'world': Task('从灵感搭世界规则、势力演化与活人群像', 'planner', ('world_cast',), '找出撑到终局的规则瓶颈与独立运转的各方群像', ('plot_arc', 'flavor', 'blueprint')),
    'plot': Task('拉通全书主线、多线变招、解中段卡壳与估容量', 'planner', ('plot_arc',), '交付贯穿全书的主线因果、逐卷变招与紧凑/展开篇幅', ('world_cast', 'blueprint', 'tools')),
    'blueprint': Task('从一句灵感推完整本书并做全书白模联查', 'planner', ('world_cast', 'plot_arc', 'blueprint'), '把故事从开头推到终局并完成六维白模验收', ('premise', 'flavor', 'serial', 'tools')),
    'plan': Task('排卷幕章大纲、定时间倍率与伏笔节奏', 'planner', ('blueprint',), '排清读者期待、时间倍率与单章核心主戏', ('scene', 'plot_arc', 'tools')),
    'scene': Task('打磨卡住的单场戏、情绪振幅与观众席反应', 'planner', ('scene',), '给出本场松紧落差、人物选择与留白收笔', ('prose',)),
    'opening': Task('写开头、试写黄金三章', 'writer', ('prose', 'opening'), '按核心体验与合适时间倍率写出抓人的开篇正文'),
    'write': Task('贴一段正文直接接着写', 'writer', ('prose',), '顺着原动作、语感与主角脾气往下续写'),
    'serial': Task('正式开书、长期连载、多版试写与收幕重构', 'ops', ('serial',), '建书库、按幕连写、幕末总结、卷末重整设定',
                   ('premise', 'flavor', 'world_cast', 'plot_arc', 'blueprint', 'scene', 'prose', 'opening', 'tools')),
    'review': Task('查稿子哪里平淡、像 AI 或丢了畅销书质感', 'editor', ('surgery',), '指出最伤追读的首要问题、原句证据与必须留住的好戏', ('opening',)),
    'revision': Task('入库精修、早章回写、合章、复盘掉追读与断点恢复', 'editor', ('revision',), '按范围修稿、核对下游影响或从断点接着推进',
                     ('surgery', 'prose', 'opening', 'blueprint', 'tools')),
    'library': Task('把旧书 TXT 拆成书库、盘点字数或导出全本', 'ops', ('library',), '无损切分入库、统计存稿或导出纯净 TXT',
                    ('flavor', 'blueprint', 'tools')),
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
    if task.role == 'writer':
        forbidden.extend([
            DOCS['world_cast'], DOCS['plot_arc'], DOCS['blueprint'],
            'references/genres/', '草稿/构盘/',
        ])
    return {
        'task': task_id,
        'role': task.role,
        'required_docs': [DOCS[k] for k in task.docs],
        'conditional_docs': [DOCS[k] for k in task.conditional],
        'forbidden_docs': forbidden,
        'stop_after': task.stop,
    }
