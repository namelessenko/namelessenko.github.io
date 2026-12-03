(() => {
    const grid = document.querySelector(".running-grid");
    if (!grid || !grid.children.length) return;

    const runs = Array.from(grid.children, card => {
        const date = card.querySelector("time").dateTime;
        return {
            card,
            date,
            year: date.slice(0, 4),
            month: Number(date.slice(5, 7)),
            distance: Number(card.dataset.distance),
            speed: card.dataset.speed === "" ? null : Number(card.dataset.speed)
        };
    });

    const months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ];
    const monthlyTotals = new Map();
    for (const run of runs) {
        if (!monthlyTotals.has(run.year)) monthlyTotals.set(run.year, Array(12).fill(0));
        monthlyTotals.get(run.year)[run.month - 1] += Math.round(run.distance * 100);
    }

    const yearFilter = document.getElementById("run-year");
    const monthFilter = document.getElementById("run-month");
    const distanceFilter = document.getElementById("run-distance");
    const sortOrder = document.getElementById("run-sort");
    const chartYear = document.getElementById("chart-year");
    for (const year of Array.from(monthlyTotals.keys()).sort().reverse()) {
        yearFilter.add(new Option(year, year));
        chartYear.add(new Option(year, year));
    }
    months.forEach((month, i) => monthFilter.add(new Option(month, String(i + 1))));

    function renderChart() {
        const totals = monthlyTotals.get(chartYear.value);
        const peak = Math.max(1, ...totals);
        const columns = totals.map((total, i) => {
            const column = document.createElement("li");
            const label = document.createElement("abbr");
            label.className = "month-label";
            label.title = months[i];
            label.textContent = months[i].slice(0, 3);

            const value = document.createElement("span");
            value.textContent = String(total / 100);
            const bar = document.createElement("span");
            bar.className = "month-bar";
            bar.style.height = (60 * total / peak) + "%";
            bar.setAttribute("aria-hidden", "true");
            column.append(label, value, bar);
            return column;
        });
        document.querySelector(".running-months").replaceChildren(...columns);
    }

    function sortRuns() {
        const order = sortOrder.value;
        const sorted = runs.slice().sort((a, b) => {
            if (order === "fastest" || order === "slowest") {
                if (a.speed === null && b.speed !== null) return 1;
                if (b.speed === null && a.speed !== null) return -1;
                const bySpeed = order === "fastest" ? b.speed - a.speed : a.speed - b.speed;
                if (bySpeed) return bySpeed;
            }
            return order === "oldest" ? a.date.localeCompare(b.date) : b.date.localeCompare(a.date);
        });
        grid.append(...sorted.map(run => run.card));
    }

    function filterRuns() {
        const year = yearFilter.value;
        const month = Number(monthFilter.value);
        const distance = distanceFilter.value;
        let count = 0;
        for (const run of runs) {
            const visible = (!year || run.year === year)
                && (!month || run.month === month)
                && (distance !== "short" || run.distance < 5)
                && (distance !== "medium" || (run.distance >= 5 && run.distance < 10))
                && (distance !== "long" || run.distance >= 10);
            run.card.hidden = !visible;
            if (visible) count++;
        }
        document.getElementById("run-count").textContent = count + " of " + runs.length + " runs";
        document.getElementById("run-empty").hidden = count > 0;
    }

    chartYear.addEventListener("change", renderChart);
    for (const control of [yearFilter, monthFilter, distanceFilter]) {
        control.addEventListener("change", filterRuns);
    }
    sortOrder.addEventListener("change", sortRuns);
    renderChart();
    sortRuns();
    filterRuns();
    document.querySelector(".running-chart").hidden = false;
    document.querySelector(".running-controls").hidden = false;

    function addMarkers(card) {
        const svg = card.querySelector(".run-route");
        const path = svg.querySelector("path");
        const group = document.createElementNS(svg.namespaceURI, "g");
        group.setAttribute("class", "run-markers");
        function addEndpoint(name, length, radius) {
            const circle = document.createElementNS(svg.namespaceURI, "circle");
            const point = path.getPointAtLength(length);
            circle.setAttribute("class", "run-" + name.toLowerCase());
            circle.setAttribute("cx", point.x);
            circle.setAttribute("cy", point.y);
            circle.setAttribute("r", radius);
            const title = document.createElementNS(svg.namespaceURI, "title");
            title.textContent = name;
            circle.append(title);
            group.append(circle);
        }
        addEndpoint("Start", 0, 3);
        addEndpoint("Finish", path.getTotalLength(), 1.8);
        svg.append(group);
        card.querySelector(".run-legend").hidden = false;
    }

    const routeCards = runs.map(run => run.card).filter(card => card.querySelector(".run-route"));
    if (!("IntersectionObserver" in window)) {
        routeCards.forEach(addMarkers);
        return;
    }
    const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            const card = entry.target;
            card.classList.remove("route-pending");
            addMarkers(card);
            observer.unobserve(card);
        }
    });
    for (const card of routeCards) {
        card.classList.add("route-pending");
        observer.observe(card);
    }
})();
