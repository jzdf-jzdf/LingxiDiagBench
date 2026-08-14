# E01：20 例验证集三策略冒烟对照

## 状态

- 状态：运行中
- 日期：2026-08-12（Asia/Shanghai）
- 性质：validation split 方法开发实验，不是最终测试
- 是否预注册：否；但在正式结果生成前冻结本文件所列比较与指标

## 唯一主要问题

在固定病例、Patient、基础模型、Verifier、最大轮数和随机种子的条件下，透明的经验信息增益选问策略相对官方 V2 是否减少重复问题并改善动态诊断表现；加入风险硬覆盖后是否能更早完成直接风险筛查。

## 假设

- H1：Adaptive-IG 相对 V2det 的 4 类或 12 类诊断表现改善，或在表现近似时降低重复率。
- H2：Adaptive-Risk 相对 Adaptive-IG 提高风险筛查覆盖率或提前首次风险筛查轮次。
- 本轮只有 20 例，主要用于工程与趋势验证，不以显著性作为成功必要条件。

## 冻结配置

| 项目 | 设置 |
|---|---|
| 数据 | LingxiDiag-16K validation，固定 20 例分层样本 |
| 统计拟合 | 其余 980 例；与评测病例 patient_id 重叠为 0 |
| Doctor/Patient/Verifier | 本地 Qwen3-8B，BF16，vLLM 0.14.1 |
| 策略 | V2det、Adaptive-IG、Adaptive-Risk |
| Patient | V3det |
| 最大轮数 | 6 |
| 并发 | 1 |
| 实验种子 | 20260812；数据抽样种子 42 |
| Doctor 解码 | temperature=0；V2 reasoning 启用并从 content 分离 |
| Patient 解码 | temperature=0.1；逐病例/逐请求固定 seed |
| Judge | 关闭 |
| Verifier | 同一个本地 Qwen3-8B，三组统一执行 |
| 测试集 | 不读取、不调参、不运行 |

## 主要指标

- 诊断：4-class Accuracy/Macro-F1；12-class exact match、Top-1、Top-3、Macro-F1。
- 效率：平均/中位轮数、问题数、对话字符数。
- 过程：近似重复问题率、话题覆盖、风险直接筛查率、首次风险筛查轮次。
- 可靠性：病例级配对差值与 bootstrap 95% CI；所有失败病例保留。

## 已知限制

- 980/20 均来自 validation；这种做法只允许方法开发，不能作为最终泛化证据。
- 同一 8B 模型承担 Doctor、Patient、Verifier，可能产生同源偏差。
- 词典特征与朴素贝叶斯是透明下界，不等同于临床概率模型。
- 20 例不足以支撑强统计结论，也不支持临床有效性主张。

## 运行事件

1. 16:07：冻结 20/980 划分，12 大类覆盖，重叠为 0；4 项单元测试通过。
2. 16:12：Adaptive-IG 单病例单轮集成通过。
3. 16:13：首次 V2det 运行因 `LLM_MAX_TOKENS=256` 截断未闭合的 `<think>`，导致 reasoning 泄漏；立即中止，无结果文件，标记为 invalid。
4. 16:14：将 V2 reasoning 打开并提高输出上限至 1024；单病例集成通过。
5. 约 16:21：正式 V2det 运行被交互会话中断；无结果文件，本地模型退出，标记为 aborted，不纳入分析。
6. 后续正式运行从头开始，三个策略均使用相同冻结配置。
