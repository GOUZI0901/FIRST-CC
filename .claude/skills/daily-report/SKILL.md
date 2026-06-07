---
name: daily-report
description: This skill should be used when the user asks to "生成日报", "写日报", "今日报告", "daily report", "工作汇报", "generate report", or mentions summarizing today's work. Generates a structured daily work report based on Git commits, file changes, and project activity.
---

# 每日工作报告

根据 Git 提交记录、代码变更和项目活动，自动生成结构化的每日工作报告。

## Overview

此 skill 在用户需要汇报当日工作时触发，自动收集代码仓库的变更数据，按功能模块分类整理，生成清晰易读的日报。适用于：
- 个人开发者的每日工作总结
- 团队站会前的快速汇报准备
- 项目进度的日常追踪

## When This Skill Applies

当用户说以下任意内容时自动激活：
- "生成日报" / "写日报" / "今日报告"
- "daily report" / "generate report"
- "今天做了什么" / "工作汇报"
- "汇总今日工作" / "总结今天"

## 工作流程

### Step 1 — 收集数据
按顺序执行以下操作：

1. **获取 Git 提交记录**
   ```bash
   git log --since="today 00:00" --author="$(git config user.name)" --format="%h %s (%ar)" --no-merges
   ```
   如果当日无提交，扩大范围到最近 24 小时：
   ```bash
   git log --since="24 hours ago" --format="%h %s (%ar)" --no-merges
   ```

2. **统计变更文件**
   ```bash
   git diff --stat HEAD@{1} HEAD 2>/dev/null || git diff --stat HEAD~1 HEAD 2>/dev/null || git diff --stat --cached 2>/dev/null || echo "无历史提交"
   ```

3. **列出具体变更**
   ```bash
   git diff --name-status HEAD@{1} HEAD 2>/dev/null || git diff --name-status HEAD~1 HEAD 2>/dev/null || git diff --name-status --cached 2>/dev/null || echo "无历史提交"
   ```

### Step 2 — 分类整理
按照以下维度对变更进行分类：

| 类别 | 匹配规则 |
|------|----------|
| 🆕 新功能 | feat, add, new, 新增 |
| 🐛 修复 | fix, bug, hotfix, 修复, patch |
| 🔧 优化 | refactor, perf, optim, 优化, improve, 重构 |
| 📝 文档 | docs, readme, 文档 |
| 🧪 测试 | test, spec, 测试 |
| 📦 其他 | 不属于以上分类的变更 |

### Step 3 — 生成报告
按照以下模板输出日报：

```markdown
# 📋 每日工作报告 — YYYY-MM-DD

## ⏱ 总体概览
- 提交次数：X 次
- 变更文件：X 个
- 代码行数：+X -Y

## ✅ 今日完成

### 🆕 新功能
- 功能描述 1
- 功能描述 2

### 🐛 修复
- 修复描述 1

### 🔧 优化
- 优化描述 1

## 📁 变更文件清单

| 文件路径 | 状态 | 说明 |
|----------|------|------|
| src/xxx.ts | M | 添加了 xxx |
| src/yyy.ts | A | 新增 yyy 模块 |

## 📌 待办事项
- [ ] 从代码 TODO/FIXME 注释提取的待办项
- [ ] 用户手动补充的待办项

## 🔜 下一步计划
- （根据当前分支和未完成功能推断，或请用户补充）

---
🤖 Generated with [Claude Code](https://claude.ai/code)
```

### Step 4 — 提取待办事项
扫描今日变更文件中的 TODO/FIXME/HACK 注释：
```bash
git diff HEAD@{1} HEAD 2>/dev/null || git diff HEAD~1 HEAD 2>/dev/null || git diff --cached 2>/dev/null | grep -E "^\+.*(TODO|FIXME|HACK)" || echo "无待办注释"
```

## 注意事项

- 如果当前目录不是 Git 仓库，改用文件修改时间筛选今日变更
- 优先使用 `git reflog` 获取今日操作记录
- 报告应简洁清晰，每条描述控制在 1-2 行
- 如果某类别下无内容，省略该类别
- 日期统一使用 `YYYY-MM-DD` 格式

## 扩展选项

用户可以在触发时添加额外要求：
- "生成日报，包含图表" — 添加可视化统计
- "生成周报" — 汇总最近 7 天的数据
- "导出日报为 MD 文件" — 将报告保存到项目目录
- "发送日报到某处" — 通过可用渠道发送报告
