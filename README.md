# HouseFit：房价线性回归实验台

一个使用 Python 标准库实现的一元线性回归项目。模型通过全批量梯度下降学习房屋面积与价格之间的关系，网页端提供散点拟合、训练动画、单步更新、异常值开关和实时估价。

![项目运行界面](docs/screenshots/dashboard.png)

## 功能

- 从 `data.json` 读取房价数据，自动识别训练集和测试集。
- 使用训练集中位数补齐缺失面积，可选择是否排除标记的异常价格。
- 对面积做标准化，对价格除以 100 后训练，降低梯度下降的数值波动。
- 展示训练 MSE、测试 MSE、测试 R²、参数 `w / b` 和训练误差轨迹。
- 支持播放训练、单步更新、回到第 0 步和按面积实时估价。
- 后端与算法只依赖 Python 标准库，无需安装第三方包。

## 运行

```powershell
python app.py
```

浏览器打开 <http://127.0.0.1:8000>。

```powershell
python -m unittest discover -s tests -v
```

## 项目结构

```text
.
├─ app.py                      # 本地 HTTP 服务与 API
├─ regression.py               # 数据清洗、梯度下降、指标计算
├─ data.json                   # 原始数据
├─ static/                     # 网页界面、图表和交互
├─ tests/test_regression.py    # 算法与数据管线测试
├─ scripts/build_report.py     # Word 报告生成脚本
└─ docs/
   ├─ screenshots/dashboard.png
   └─ 房价线性回归实验报告.docx
```

## 数据与实验设置

- 原始样本：30 条。
- 默认设置：学习率 `0.18`，更新 `25` 次，排除 1 条异常价格。
- 缺失面积：使用训练集有效面积中位数 `98.1 m²` 补齐。
- 可用训练样本：23 条；测试样本：6 条。
- 默认结果：训练 MSE（缩放后）`0.018`，测试 MSE `58.9`，测试 R² `0.991`。

## GitHub 仓库

<https://github.com/gzh-sudo/house-price-linear-regression>
