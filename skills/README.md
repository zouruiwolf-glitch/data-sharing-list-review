# AI 智能体 Skill 安装指南

本项目支持以 **Skill** 形式安装到 OpenClaw、CoPaw、Claude Code 等 AI 智能体平台，实现对话式审核。

---

## 方式一：OpenClaw / Claude Code / Cursor（标准 Agent Skills）

### 本地安装

```bash
# 1. 克隆项目
git clone <repo-url> data-sharing-list-review
cd data-sharing-list-review

# 2. 复制 Skill 到 OpenClaw 技能目录
mkdir -p ~/.openclaw/skills/
cp -r skills/openclaw ~/.openclaw/skills/data-sharing-review

# 3. 安装依赖
pip3 install python-docx

# 4. 验证
openclaw skills list --eligible
```

### 工作区安装（推荐团队协作）

```bash
# 在项目工作区中创建 skills 目录
mkdir -p <workspace>/skills/
cp -r skills/openclaw <workspace>/skills/data-sharing-review
```

工作区 Skill 优先级高于全局 Skill，适合不同项目使用不同版本。

### ClawHub 安装（未来发布）

```bash
# 发布到 ClawHub 后，用户可直接安装
clawhub install data-sharing-review
# 或
npx clawhub@latest install data-sharing-review
```

---

## 方式二：CoPaw（阿里）

```bash
# 1. 复制 Skill 配置
cp -r skills/copaw ~/.copaw/skills/data-sharing-review

# 2. 安装依赖
pip3 install python-docx

# 3. 重启 CoPaw
copaw restart

# 4. 在钉钉/飞书中 @CoPaw 使用
```

---

## 方式三：一键脚本（跨平台）

如果不想手动配置，运行跨平台安装脚本：

```bash
python3 scripts/install_mcp.py
```

脚本会自动检测平台、生成配置、验证启动。

---

## Skill 文件说明

| 文件 | 平台 | 格式 | 说明 |
|------|------|------|------|
| `skills/openclaw/SKILL.md` | OpenClaw / Claude Code / Cursor | YAML frontmatter + Markdown | 标准 Agent Skills 格式 |
| `skills/copaw/skill.yaml` | CoPaw | YAML | CoPaw 专用 Skill 配置 |
| `skills/README.md` | 通用 | Markdown | 本安装指南 |
