# M3 离线试点流程

[流程实现](../../src/learning/pilot.py) · [回归用例](../../tests/test_m3_pilot.py) · [测量协议](../measurement/protocol-v1.md)

**用途仅限虚构数据演练。** 单进程串行调用，无网络、无模型账单、无持久化、无身份映射。协议里的确认、送达与澄清在这里分别指脚本传入显式布尔值、流程返回提示、流程返回纠错文本。尚未验证真人看到了这些内容，也未执行真人招募、评分、随访或删除。

在仓库根目录运行 `python -m pytest -q tests/test_m3_pilot.py`。以下示例在同一目录的 Python 中可运行。

```python
from src.learning.pilot import DISCLOSURE, LESSON, NOTICE, Pilot

p = Pilot(seed=42)
print(NOTICE)
pid = p.enroll("fiction-001", consent=True)
print(DISCLOSURE)
question = p.act(pid, "start", "open", 1, phase="pre", ack=True)
print(question["view"])
print(p.act(pid, "finish", "submit", 90, score=4, choice="建议 A",
            answer="仅凭两组差异还不能推断因果。")["feedback"])
print(LESSON)
offer = p.act(pid, "judge", "initial", 100)
if offer["offered"]:
    print(offer["prompt"])
    p.act(pid, "decline", "decide", 101, accept=False)
print(p.act(pid, "ask", "help", 110, mode="guided_hints", message="请给一个提示。"))
p.act(pid, "stop", "withdraw", 120)
p.act(pid, "erase", "delete", 121)
assert not p.events
```

## 演练约定

- `Pilot.schedule` 在入组前生成。两轮各 12 个 M1 区组行，每轮独立打乱，无放回。每人的前测、即时、延迟使用不同题组，保留一组备用。前测提交后按 0–4 分、5–8 分分层，层内每两人随机排列一次两组。轮换和两层各用独立随机流。种子及生成顺序仅供重放，真人分配须另行隐藏。
- `at` 是各人入组以来的整数秒。三次测验依次以 `pre`、`immediate`、`delayed_7d` 开始，均须确认 `DISCLOSURE`。随访开题和提交均限即时测验结束后第 6 至 8 天，两个端点都包括。演练脚本控制学习时长，模块未强制学习倒计时。
- 每次 `open` 只返回新会话编号与 M1 的当前题面。禁止将研究事件、轮换表、先前答卷、纠错内容或教学历史拼入测验。采用固定 AI 建议条件，测验中拒绝教学帮助和干预。结束时按实际展示次序返回真相摘要和逐条澄清。
- `submit` 的 `score` 是外部注入的虚构 0–8 整数，不能用于真人自报评分。`choice` 是本次判断针对的展示标签或空串，采纳与否须另行记录。`skip` 表示主动跳过，`lost` 表示技术丢失，两者均无分数。前测缺测结束流程且不分组，即时缺测仍可随访。未到访者不开题，在分析层标注失访。
- 使用独立图书馆案例，避免复用 M2 默认的轮换题 L1-A-PRE。`initial` 表示学习者已完成初判，只执行一次。当前为 `proactive` 时给一次可拒绝的邀请，`on_request` 等待提问。`decide(accept=...)` 记录选择。两组均可通过 `help` 调用 M2 离线回放。`switch(arm=...)` 立即改动当前策略，取消待选邀请，保留初次分配，不产生第二次提示。
- 操作编号只用随机或虚构值。按人和操作编号去重，重试忽略传输时间。最近一次请求可取回同一响应，更早的重试仅确认处理过，避免重新展示已拒提示。改动操作或载荷会报冲突。`charge(cents=...)` 以非负整数模拟记账，默认每人 100、全体 2400 **测试单位**，超限整笔拒绝。真人预算、币种、计费方与预扣机制尚待确定。

## 数据边界

`p.events` 是研究侧的事件副本，每行含 `event_id`、`pid`、`action`、`at`。各操作显式选取允许字段，含轮换行、任务及私有展示映射、阶段、分层及分组、模拟成绩、用时、选择、帮助模式和费用。不会写入原始请求、作答文本、提问、操作编号或身份字段。事件属于 M3 演练记录，不能直接充当 M1 评分实体。仅用生成的虚构编号，不接受真实个人信息。

`withdraw` 立即停止后续研究操作，保留此前记录，仍可删除。`delete` 清除实例内该人的研究事件、会话与重试缓存。若当时正在测验，两种操作均同时返回澄清。已消耗的预算、分配队列进度及防止旧入组请求复活的操作编号摘要保留到实例销毁。已导出的副本无法在此级联删除。真实使用前还须验证身份与研究库物理分离、访问控制、并发重试、备份与派生报告删除、保留期限、风险说明和适用伦理审查。
