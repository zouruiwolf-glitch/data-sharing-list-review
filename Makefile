# 数据共享清单智能审核系统 — 常用命令

PYTHON := python3
TEST_DIR := tests
REVIEW_SCRIPT := review.py
REPORTS_DIR := reports

.PHONY: help install test review-example clean

help:
	@echo "可用命令："
	@echo "  make install      安装依赖"
	@echo "  make test         运行 unittest 测试套件"
	@echo "  make review-example  运行单文档示例审核（需存在示例 docx）"
	@echo "  make clean        清理缓存与生成文件"

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m unittest discover $(TEST_DIR) -v

review-example:
	$(PYTHON) $(REVIEW_SCRIPT) --input "附件1-5：数据共享清单（试运行环节）.docx" --style government --output-dir $(REPORTS_DIR)

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf $(REPORTS_DIR) 2>/dev/null || true
