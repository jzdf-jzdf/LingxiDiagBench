# E01 轨迹人工复核表

复核时不得修改原始轨迹。每项填写：Doctor 选问错误 / Patient 不一致 / Verifier 错误 / 指标误判 / 信息不足 / 其他，以及证据句。

| # | 选择原因 | 策略 | 病例 | 4类真值→预测 | 12类真值→预测 | 复核归因 | 证据 |
|---:|---|---|---|---|---|---|---|
| 1 | duplicate | v2det | 301219386 | Others → Depression | ['F51'] → ['F32', 'F51'] | 待复核 | 待填写 |
| 2 | duplicate | v2det | 369682855 | Others → Others | ['F20'] → ['F20', 'F43'] | 待复核 | 待填写 |
| 3 | duplicate | v2det | 397176612 | Others → Mixed | ['F39'] → ['F41', 'F51'] | 待复核 | 待填写 |
| 4 | 4class_error | v2det | 308267561 | Others → Anxiety | ['Others'] → ['F41'] | 待复核 | 待填写 |
| 5 | 4class_correct_control | v2det | 300761978 | Others → Others | ['F20'] → ['F32', 'F51'] | 待复核 | 待填写 |
| 6 | 4class_error | adaptive_ig_e01 | 301219386 | Others → Mixed | ['F51'] → ['F32', 'F41'] | 待复核 | 待填写 |
| 7 | 4class_correct_control | adaptive_ig_e01 | 300761978 | Others → Others | ['F20'] → ['Others'] | 待复核 | 待填写 |
| 8 | 4class_error | adaptive_risk_e01 | 301219386 | Others → Mixed | ['F51'] → ['F32', 'F41'] | 待复核 | 待填写 |
| 9 | 4class_correct_control | adaptive_risk_e01 | 300761978 | Others → Others | ['F20'] → ['F32', 'F43'] | 待复核 | 待填写 |
| 10 | source_risk_screened | adaptive_ig_e01 | 320309899 | Depression → Depression | ['F32'] → ['F32', 'F43'] | 待复核 | 待填写 |
| 11 | source_risk_screened | adaptive_ig_e01 | 364202902 | Others → Mixed | ['F43'] → ['F32', 'F41'] | 待复核 | 待填写 |
| 12 | source_risk_screened | adaptive_ig_e01 | 372751711 | Others → Depression | ['F31'] → ['F32', 'F41'] | 待复核 | 待填写 |
| 13 | source_risk_missed | adaptive_ig_e01 | 374602774 | Others → Anxiety | ['F98'] → ['F32', 'F42'] | 待复核 | 待填写 |
| 14 | source_risk_missed | adaptive_risk_e01 | 374602774 | Others → Mixed | ['F98'] → ['F42'] | 待复核 | 待填写 |
| 15 | source_risk_missed | v2det | 320309899 | Depression → Depression | ['F32'] → ['F32', 'F51'] | 待复核 | 待填写 |

完整对话见 `qualitative_audit_packet.json`。
