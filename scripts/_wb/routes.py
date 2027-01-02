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
    'architecture': ('references/methods/architecture.md', '全书架构'),
    'writing': ('references/methods/writing.md', '正文实战'),
    'surgery': ('references/methods/surgery.md', '实读审改'),
    'serial': ('references/flows/serial.md', '立项与连载'),
    'revision': ('references/flows/revision.md', '修订与恢复'),
    'library': ('references/flows/library.md', '作品管理'),
    'tools': ('references/flows/tools.md', '书库命令'),
}
DOCS = {k: path for k, (path, _) in DOC_META.items()}

TASKS: dict[str, Task] = {
    'idea': Task('找脑洞、定核心体验与审美取舍、起书名简介、调用拆书卡借骨', 'planner', ('premise',), '淘汰工整废案，给出核心体验方向、野性钩子或借骨方案', ('flavor', 'world_cast')),
    'flavor': Task('定单书文风、四维配置、主角锐度与破味边界', 'planner', ('flavor',), '定出本书风味契约、破味禁区与冷启动锚点', ('premise',)),
    'world': Task('搭世界规则、压测瓶颈、立活人群像与建卡规范', 'planner', ('world_cast',), '找出撑到终局的规则瓶颈、独立群像与建卡口径', ('architecture', 'flavor')),
    'architecture': Task('拉通全书主线、估容量、排卷幕章与六维白模联查', 'planner', ('architecture',), '交付主线因果、自然幕容量、百万字续航与白模验收', ('world_cast', 'tools')),
    'blueprint': Task('从一句灵感推完整本书并完成全书白模验收', 'planner', ('world_cast', 'architecture'), '把故事从开头推到终局并完成六维白模验收', ('premise', 'flavor', 'serial', 'tools')),
    'scene': Task('打磨卡住的单场戏、情绪振幅、观众席与知识冲突场', 'planner', ('writing',), '给出本场松紧落差、人物选择与留白收笔（读 §二）', ('architecture',)),
    'opening': Task('写开头、试写黄金三章或按首幕连写前两万字', 'writer', ('writing',), '按核心体验与合适时间倍率一气呵成写出抓人的开篇正文（读全册）'),
    'write': Task('按整幕/半幕 pack 一气呵成连写正文，或贴一段正文续写', 'writer', ('writing',), '在同一连贯气口里写完本轮整幕/半幕正文（读 §一–§四）'),
    'serial': Task('正式开书、一幕/半幕连写、幕末双线结算与卷末归档', 'ops', ('serial',), '建书库、一幕/半幕连写、整幕审改、双线结算与涌现改道',
                   ('premise', 'flavor', 'world_cast', 'architecture', 'writing', 'tools')),
    'review': Task('查稿子哪里平淡、像 AI 或丢了畅销书质感', 'editor', ('surgery',), '指出最伤追读的首要问题、原句证据与必须留住的好戏'),
    'revision': Task('入库精修、早章回写、合章、复盘掉追读与断点恢复', 'editor', ('revision',), '按范围修稿、核对下游影响或从断点接着推进',
                     ('surgery', 'writing', 'tools')),
    'library': Task('把旧书 TXT 拆成书库、盘点字数或导出全本', 'ops', ('library',), '无损切分入库、统计存稿或导出纯净 TXT',
                    ('flavor', 'architecture', 'tools')),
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
            DOCS['world_cast'], DOCS['architecture'],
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
