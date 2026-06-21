# pyenv 命令详解

`pyenv` 是一个轻量级的 Python 版本管理工具，允许你在同一系统上安装和管理多个 Python 版本，并在不同项目间切换。

## 常用命令详解

### 1. 安装与版本管理

```bash
# 查看可安装的 Python 版本
pyenv install --list

# 安装指定版本
pyenv install 3.11.4

# 安装最新稳定版
pyenv install 3.12

# 卸载指定版本
pyenv uninstall 3.11.4

# 查看已安装版本
pyenv versions
```

### 2. 版本切换

```bash
# 设置全局默认版本（影响所有终端）
pyenv global 3.11.4

# 设置当前目录版本（项目级，会创建 .python-version 文件）
pyenv local 3.11.4

# 设置当前 shell 会话版本（临时）
pyenv shell 3.11.4

# 查看当前生效版本
pyenv version

# 查看版本来源（显示版本是如何被设置的）
pyenv version-name
```

### 3. 版本优先级

优先级从高到低：
1. `PYENV_VERSION` 环境变量
2. `pyenv shell` 设置
3. `pyenv local` 设置（`.python-version` 文件）
4. `pyenv global` 设置
5. 系统 Python

### 4. 命令前缀执行

```bash
# 使用指定版本执行命令
pyenv exec python -c "print('hello')"

# 使用指定版本运行脚本
pyenv exec python script.py

# 查看指定版本的路径
pyenv root           # pyenv 安装根目录
pyenv prefix         # 当前版本安装路径
pyenv prefix 3.11.4  # 指定版本路径
```

### 5. rehash（重建 shim）

```bash
# 安装新包后需要 rehash 以更新 shim
pyenv rehash
```

### 6. 虚拟环境管理（需 pyenv-virtualenv 插件）

```bash
# 创建虚拟环境
pyenv virtualenv 3.11.4 myenv

# 删除虚拟环境
pyenv virtualenv-delete myenv

# 列出虚拟环境
pyenv virtualenvs

# 激活虚拟环境（通过 local/shell）
pyenv local myenv
pyenv shell myenv
```

### 7. 其他实用命令

```bash
# 查看 pyenv 版本
pyenv --version

# 查看帮助
pyenv help
pyenv help install

# 查看安装目录
pyenv root

# 初始化（通常在 shell 配置中）
pyenv init -

# 查看哪些命令会被 shim
pyenv whence python
pyenv whence pip
```

## Shell 配置

在 `~/.zshrc` 或 `~/.bashrc` 中添加：

```bash
export PYENV_ROOT="$HOME/.pyenv"
[[ -d $PYENV_ROOT/bin ]] && export PATH="$PYENV_ROOT/bin:$PATH"
eval "$(pyenv init -)"
# 如果使用 virtualenv 插件
eval "$(pyenv virtualenv-init -)"
```

## 常见问题

| 问题 | 解决方案 |
|------|----------|
| 安装失败 | 确保有编译依赖：`brew install openssl readline sqlite3 xz zlib` (macOS) |
| 版本不生效 | 检查优先级，确保 shell 配置正确加载 |
| pip 找不到 | 执行 `pyenv rehash` |
| 版本切换慢 | 使用 `pyenv shell` 临时切换比 `local/global` 更快 |