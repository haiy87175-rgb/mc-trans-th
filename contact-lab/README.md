# Contact Lab · 支撑切换实验室

**轻触时读数一致，能说明承重时也一样吗？** 先给两块支撑板相同的探测动作，再让机身转移载荷。下面两条曲线在前 200 ms 重合，之后逐渐分开。

![两种支撑条件下的机身下沉曲线](preview.png)

[下载仓库 ZIP](https://github.com/haiy87175-rgb/mc-trans-th/archive/refs/heads/main.zip)，解压后双击 `contact-lab/index.html`。页面完全离线，图表来自模型计算，无需安装 Python。也可以[单独下载 HTML](https://raw.githubusercontent.com/haiy87175-rgb/mc-trans-th/main/contact-lab/index.html) 并另存为网页。

## 两个可以亲手验证的问题

**01　承载能力**　保留默认的 4 mm 探测位移和 30 N 阈值。前 200 ms 右前脚法向力峰值为 19.79 N，未触及阈值。两次仿真的四个接触通道、加速度、角速度、机身高度和倾角逐点一致。到 231 ms，试验板触发刚度变化。转移期最大下沉为 21.43 mm，对照板为 5.02 mm。把探测位移调到 10 mm，再看差异是否提前出现。

这个反例有明确边界。两块板在越过阈值前使用相同的方程，早期观测本来就无法区分它们。阈值和失效过程由模型指定，不能由此推断真实地面的承载能力。

**02　切换时机**　把实际触地时间设为 50 ms，传感器延迟设为 10 ms。在第 6 ms 注入一个持续 2 ms 的误报。单次触发策略立即响应，连续三次确认策略等到第 64 ms 才切换。把误报延长到 8 ms，第二种策略也会在第 10 ms 提前切换。采样周期为 2 ms，三个连续采样点只跨越 4 ms。

## 复现 / Reproduce

Tested on Windows with Python 3.12.10. Run in this directory. The two CSV exporters are optional and refuse to overwrite existing files.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe build.py
```

| Source | What it does |
| --- | --- |
| [support_evidence.py](support_evidence.py) | Floating body with four sliding supports, procedural MuJoCo geometry and a compliant front-right plate. The optional CLI sweeps 3 depths × 5 thresholds × 2 integration steps. |
| [foot_handover.py](foot_handover.py) | Standard-library sagittal model. Compares 7 policies across 72 timing conditions. Run directly to export a CSV and compare two step sizes. |
| [build.py](build.py) | Rebuilds index.html from both models. No external dataset or network request. |
| [test_lab.py](test_lab.py) | Checks contact timing, false pulses, static load, observation equality, divergence and numerical sensitivity. |

## How to interpret the plots

Open **index.html** locally. The Chinese interface provides two experiments. In **01**, compare a load-sensitive plate with an intact reference. The vertical dashed line marks load transfer. When normal force first exceeds the threshold, the model reduces spring stiffness from 60,000 to 3,500 N/m and shifts equilibrium down 25 mm. This is a scripted counterexample to inferring load capacity from light contact alone.

In **02**, compare switching policies using simulated touchdown time, sensor lag and false pulses. The dashed line marks touchdown. The oracle uses true contact time and serves only as a reference. The model allows the old support to remain available until unloaded, so waiting carries no locomotion cost here. Compare switch times alongside peak drop.

The explorer uses a 1 ms integration step, plots every second sample and calculates peaks at full resolution. In the 504 timing cases, halving the step changed peak drop by at most **0.253 mm** in the tested environment. This checks numerical sensitivity only. The two models have different dynamics and angle definitions. Their peak values should not be pooled. No physical robot was tested.

[MIT](LICENSE) covers this project's source and interface. MuJoCo and NumPy are installed separately under their respective licenses.
