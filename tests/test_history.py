"""A rewrite can use only evidence available before the target chapter."""
import json
from pathlib import Path
import tempfile
import unittest

from _helpers import run_cli


class HistoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.book = Path(tmp.name)
        self.cli('init', '--stage', 'serial')
        for n in range(1, 4):
            self.write(f'正文/C{n:03d}.md', f'# 第{n}章 过关\n\n第{n}份手稿留在柜台上。\n')

    def write(self, rel, text):
        (self.book / rel).write_text(text, encoding='utf-8')

    def cli(self, *args):
        res = run_cli('-C', str(self.book), *args, '--json')
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        return json.loads(res.stdout)

    def test_rewrite_early_chapter_preserves_only_prior_evidence(self):
        self.write('设定/作品设定.md', '''## 创作基因
- C003 禁泄基因
## 世界刻度
- C001 旧刻度。
## 规则与势力
### 入关令（禁泄头衔）
- C001 关口收税。
- 当前证据：禁泄现状。
- C002 令牌禁泄。
## 原生样段
未注明来源的禁泄样段不应出现在这里。
### 切片 1（来源：C001）
街角的风吹到门口，银钱在盘子里打了个转。
### 切片 2（来源：第二章）
禁泄当章样段在夜半时分露出真相。
### 切片 3（来源：C003）
禁泄未来样段在夜半时分露出真相。
''')
        self.write('设定/人物.md', '''## 核心人物
### 老韩（C001登场，禁泄身份）
- C001 他要过关。
- 关系现状：禁泄关系。
- C003 禁泄去向。
- 远期演进与未揭底牌：C001 禁泄暗线。
## 归档与退场人物
| 姓名 | 退场去向 | 留存关系 |
|---|---|---|
| 小钱 | C003 禁泄退场 | 禁泄欠款 |
''')
        self.write('大纲/全书规划.md', '''### 第1幕 过关（C001-C003）
- 幕初→幕末状态变更合同：禁泄终局。
### C002
- 核心主戏：抽查关税。
- 本场召唤清单：
  - 出场人物：老韩、小钱
  - 动用规则与器物：入关令
  - 关联伏笔：F01、F02、F03
''')
        self.write('记忆/状态账.md', '''## 本幕热态
- 截至章号：C003
- 禁泄热态。
## 不可逆总账
| 事实 | 来源章号 | 持续影响 | 后续变动 |
|---|---|---|---|
| 开关 | C001 | 禁泄后果 | C002 禁泄变动 |
| 禁泄事件 | C001-C003 | | |
| 禁泄传闻 | 待核 | | |
## 伏笔台账
| ID | 铺垫 | 埋设章 | 谁知道 | 预计回收 | 实际回收 |
|---|---|---|---|---|---|
| F01 | 碎银 | C001 | 禁泄知情 | C002 禁泄计划 | C003 禁泄实收 |
| F02 | 禁泄伏笔 | C002 | 读者 | C002 | 待收 |
| F03 | 禁泄无来源 | 待核 | 读者 | C002 | 待收 |
## 阶段快照
### 截至 C001
- 旧快照：还剩三文钱。
- 第三章 禁泄追加。
### 截至 C003
- 禁泄未来快照。
### 日期不详
- 禁泄未知快照。
''')
        data = self.cli('pack', 'C002')
        self.assertTrue(data['meta']['historical_rewrite'])
        self.assertEqual(data['meta']['progress']['total_han'],
                         self.cli('status')['progress']['total_han'])
        self.assertEqual(data['meta']['progress']['target_act_range'], 'C001-C003')
        self.assertNotIn('禁泄', json.dumps(data, ensure_ascii=False))
        layers = {item['id']: item['content'] for item in data['layers']}
        self.assertIn('银钱在盘子里', layers['L0_BOOK_CONSTANTS'])
        self.assertIn('旧刻度', layers['L0_BOOK_CONSTANTS'])
        self.assertIn('开关', layers['L1_ACT_STATE'])
        self.assertIn('还剩三文钱', layers['L1_ACT_STATE'])
        self.assertIn('第1份手稿', layers['L2_ACT_PROSE'])
        self.assertIn('关口收税', layers['L3_SUMMONED'])
        self.assertIn('他要过关', layers['L3_SUMMONED'])
        self.assertIn('碎银', layers['L3_SUMMONED'])
        self.assertIn('抽查关税', layers['L4_TARGET_OUTLINE'])
        self.assertEqual(len(data['meta']['warnings']['due_foreshadowing']), 1)

    def test_latest_chapter_is_a_rewrite_but_next_chapter_is_not(self):
        self.write('记忆/状态账.md', '## 本幕热态\n- 截至章号：C002\n- 早期热态。\n- C003 末章变故。\n')
        self.write('设定/作品设定.md', '## 原生样段\n### 切片 1（来源：C003）\n他掀起桌布，桌下还蹲着个打瞌睡的小孩。\n')
        rewrite = self.cli('pack', 'C003')
        self.assertTrue(rewrite['meta']['historical_rewrite'])
        self.assertTrue(rewrite['meta']['cold_start'])
        self.assertIn('C002', rewrite['meta']['warnings']['rewrite_spoiler_risk'][0])
        text = json.dumps(rewrite, ensure_ascii=False)
        self.assertIn('早期热态', text)
        self.assertNotIn('末章变故', text)
        self.assertNotIn('掀起桌布', text)
        ordinary = self.cli('pack', 'C004')
        self.assertFalse(ordinary['meta']['historical_rewrite'])
        self.assertIn('末章变故', json.dumps(ordinary, ensure_ascii=False))
        self.assertIn('掀起桌布', json.dumps(ordinary, ensure_ascii=False))

    def test_rewrite_ignores_previous_pack_and_retired_flavor_examples(self):
        self.write('设定/风味契约.md', '## 叙述目光与实物落点\n- 行商先看分量。\n- C002 后改看银票。\n'
                   '## 冷启动质感锚点\n> 银票在袖子里。\n')
        self.write('大纲/全书规划.md', '### 第1幕 过关（C001-C003）\n### C002\n- 核心主戏：查税。\n')
        (self.book / '草稿').mkdir(exist_ok=True)
        self.write('草稿/pack_C001.md', '<!-- L0_BOOK_CONSTANTS -->\n旧包\n')
        data = self.cli('pack', 'C002', '--delta', '--out', '草稿/回写.md')
        self.assertTrue(data['meta']['delta_fallback'])
        self.assertFalse(data['meta']['delta_mode'])
        text = (self.book / '草稿/回写.md').read_text(encoding='utf-8')
        self.assertIn('行商先看分量', text)
        self.assertIn('历史回写', text)
        self.assertNotIn('银票', text)
