"use strict";

const form = document.querySelector("#filters");
if (form) {
  const start = form.elements.start;
  const end = form.elements.end;
  form.querySelectorAll("select").forEach((select) => {
    select.addEventListener("change", () => form.requestSubmit());
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (start.value && end.value && end.value < start.value) {
      end.setCustomValidity("Choose an end date on or after the start.");
      end.reportValidity();
      return;
    }
    const params = new URLSearchParams(
      [...new FormData(form)].filter(([, v]) => v),
    );
    location.search = params.toString();
  });
  form.oninput = () => end.setCustomValidity("");
  form.querySelectorAll("[data-days]").forEach((button) => {
    button.onclick = () => {
      const days = Number(button.dataset.days);
      const now = new Date();
      end.value = days ? now.toISOString().slice(0, 10) : "";
      now.setUTCDate(now.getUTCDate() - days + 1);
      start.value = days ? now.toISOString().slice(0, 10) : "";
      end.setCustomValidity("");
      form.requestSubmit();
    };
  });
}

document.querySelectorAll(".pop").forEach((menu) => {
  document.addEventListener("click", (e) => {
    if (!menu.contains(e.target)) menu.open = false;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") menu.open = false;
  });
});
document.querySelectorAll(".run-row").forEach((row) => {
  row.onclick = (e) => {
    if (!e.target.closest("a") && !window.getSelection().toString())
      row.querySelector("a").click();
  };
});
const windowSelect = document.querySelector("#window");
if (windowSelect)
  windowSelect.onchange = () => location.assign(windowSelect.value);

function draw() {
  const series = JSON.parse(document.querySelector("#series").textContent);
  const categories = JSON.parse(
    document.querySelector("#breakdown").textContent,
  );
  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.font.size = 11;
  Chart.defaults.color = "#738098";
  Chart.defaults.animation = false;
  Chart.defaults.plugins.legend.display = false;
  Chart.defaults.maintainAspectRatio = false;
  const labels = series.map((row) =>
    new Date(row.date).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    }),
  );
  function line(field, color, small) {
    return {
      data: series.map((row) => row[field]),
      borderColor: color,
      borderWidth: small ? 2 : 2.8,
      pointRadius: small || series.length > 35 ? 0 : 3,
      pointBackgroundColor: "#fff",
      pointBorderWidth: 2,
      pointHoverRadius: 5,
      tension: 0.32,
      cubicInterpolationMode: "monotone",
      fill: true,
      backgroundColor: ({ chart }) => {
        const fill = chart.ctx.createLinearGradient(0, 0, 0, chart.height);
        fill.addColorStop(0, color + "40");
        fill.addColorStop(1, color + "02");
        return fill;
      },
    };
  }
  document.querySelectorAll(".spark canvas").forEach((canvas) => {
    const field = canvas.dataset.field;
    const color = getComputedStyle(canvas).getPropertyValue("--accent").trim();
    if (series.length > 1)
      new Chart(canvas, {
        type: "line",
        data: { labels, datasets: [line(field, color, true)] },
        options: {
          events: [],
          scales: { x: { display: false }, y: { display: false } },
          layout: { padding: 2 },
        },
      });
  });

  const metric = document.querySelector("#metric");
  const colors = {
    pass_rate: "#684cf2",
    failures: "#eb5268",
    avg_duration: "#3980ed",
  };
  let chart;
  function update() {
    const key = metric.value;
    const format = (n) =>
      key === "pass_rate"
        ? n + "%"
        : key === "avg_duration"
          ? Math.round(n) + "s"
          : n;
    if (chart) chart.destroy();
    chart = new Chart(document.querySelector("#trend"), {
      type: "line",
      data: { labels, datasets: [line(key, colors[key], false)] },
      options: {
        interaction: { intersect: false, mode: "index" },
        plugins: {
          tooltip: {
            displayColors: false,
            padding: 12,
            callbacks: {
              label: (ctx) =>
                metric.selectedOptions[0].text + ": " + format(ctx.parsed.y),
            },
          },
        },
        scales: {
          y: {
            border: { display: false, dash: [4, 4] },
            grid: { color: "#e5e8f1", drawTicks: false },
            ticks: { padding: 10, maxTicksLimit: 6, callback: format },
            beginAtZero: key !== "pass_rate",
            suggestedMax: key === "pass_rate" ? 100 : undefined,
          },
          x: {
            border: { display: false },
            grid: { display: false },
            ticks: { padding: 8, maxRotation: 0, maxTicksLimit: 8 },
          },
        },
      },
    });
  }
  metric.onchange = update;
  update();
  if (!categories.length) return;
  const palette = [
    "#694cef",
    "#f69c44",
    "#3692f5",
    "#19b8a0",
    "#f16d82",
    "#a1acc3",
  ];
  const fills = categories.map(
    (_, i) => palette[i] || "hsl(" + ((i * 137) % 360) + " 64% 60%)",
  );
  document
    .querySelectorAll(".legend i")
    .forEach((dot, i) => (dot.style.background = fills[i]));
  new Chart(document.querySelector("#donut"), {
    type: "doughnut",
    data: {
      labels: categories.map((item) => item.category),
      datasets: [
        {
          data: categories.map((item) => item.count),
          backgroundColor: fills,
          borderWidth: 2,
          hoverOffset: 3,
        },
      ],
    },
    options: { cutout: "72%", plugins: { tooltip: { enabled: false } } },
  });
}
if (document.querySelector("#series")) document.fonts.ready.then(draw);
