(() => {
    "use strict";
    const root = document.querySelector("#chess-insights");
    if (!root) return;

    const $ = (selector, parent = root) => parent.querySelector(selector);
    const el = (tag, cls, text) => {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    };
    function button(text, label) {
        const node = el("button", "", text);
        node.type = "button";
        if (label) node.setAttribute("aria-label", label);
        return node;
    }
    function svgNode(tag, attrs, parent) {
        const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
        for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
        parent.append(node);
        return node;
    }

    const nf = new Intl.NumberFormat("en");
    const pf = new Intl.NumberFormat("en", {style: "percent", maximumFractionDigits: 1});
    const formatDate = options => new Intl.DateTimeFormat("en-GB", {timeZone: "UTC", ...options});
    const fullDate = formatDate({day: "numeric", month: "short", year: "numeric"});
    const monthName = formatDate({month: "long", year: "numeric"});
    const dayMonth = formatDate({day: "numeric", month: "short"});
    const shortMonth = formatDate({month: "short", year: "2-digit"});
    const dayMs = 86400000;
    const timestamp = iso => Date.parse(iso + "T00:00:00Z");
    const isoDay = ms => new Date(ms).toISOString().slice(0, 10);
    const title = value => value.charAt(0).toUpperCase() + value.slice(1);
    const modes = {rapid: "#245c93", blitz: "#a05b32", bullet: "#77609b", daily: "#33796c"};
    const outcomes = {win: ["Wins", "#33755e"], draw: ["Draws", "#7d858a"], loss: ["Losses", "#aa5a4b"]};
    const heat = ["#eff1ef", "#d0e0df", "#aac8c8", "#649694", "#325f60"];
    const activityLevel = n => Number(n >= 1) + Number(n >= 2) + Number(n >= 4) + Number(n >= 8);
    const record = () => ({total: 0, win: 0, draw: 0, loss: 0});
    const recordLine = r => nf.format(r.win) + " wins · " + nf.format(r.draw) + " draws · " + nf.format(r.loss) + " losses";

    // The importer writes newest first. Process oldest first so each date retains its closing rating.
    const rows = JSON.parse(document.getElementById("chess-chart-data").textContent);
    const games = rows.reverse().map(([date, mode, color, result, rating, opening]) =>
        ({date, mode, color, result, rating, opening}));
    if (!games.length) return;
    const lastDate = games[games.length - 1].date;
    const archiveEnd = timestamp(lastDate);
    const plot = $("#chess-plot");
    const modeNames = Object.keys(modes).filter(mode => games.some(g => g.mode === mode));
    const tabs = Array.from(root.querySelectorAll('[role="tab"]'));
    let mode = "all";
    let view = "rating";
    let from = games[0].date;
    let selectedMonth = lastDate.slice(0, 7);
    let openingOrder = "frequency";
    let filtered = [];
    let days = new Map();

    function applyFilters() {
        const span = Number($("#chess-period").value);
        from = span ? isoDay(archiveEnd - (span - 1) * dayMs) : games[0].date;
        filtered = games.filter(g => g.date >= from && (mode === "all" || g.mode === mode));
        days = new Map();
        for (const g of filtered) {
            if (!days.has(g.date)) days.set(g.date, {...record(), ratings: {}});
            const day = days.get(g.date);
            day.total++;
            day[g.result]++;
            if (Number.isFinite(g.rating)) day.ratings[g.mode] = g.rating;
        }
        selectedMonth = filtered.length ? filtered[filtered.length - 1].date.slice(0, 7) : lastDate.slice(0, 7);
        render();
    }

    function heading(text, note) {
        const row = el("div", "chart-heading");
        row.append(el("h3", "", text));
        if (note) row.append(el("span", "chart-note", note));
        plot.append(row);
        return row;
    }
    function readout(live = "polite") {
        const node = el("output", "chart-readout");
        node.setAttribute("aria-live", live);
        plot.append(node);
        return node;
    }
    function legendItem(label, color) {
        const item = el("span", "legend-item");
        const dot = el("i", "legend-dot");
        dot.style.backgroundColor = color;
        item.append(dot, document.createTextNode(label));
        return item;
    }
    function empty(text) { plot.append(el("p", "empty-chart", text)); }

    function ratingChart() {
        const head = heading("Daily closing rating");
        const activeDays = Array.from(days).filter(([, d]) => Object.keys(d.ratings).length);
        if (!activeDays.length) return empty("No rated games in this selection.");
        const series = modeNames.map(name => ({
            name, points: activeDays.filter(([, d]) => d.ratings[name] !== undefined)
        })).filter(s => s.points.length);
        const legend = el("div", "chart-legend");
        for (const s of series) legend.append(legendItem(title(s.name), modes[s.name]));
        head.append(legend);

        const svg = svgNode("svg", {class: "rating-svg", role: "slider", tabindex: 0,
            "aria-label": "Daily closing rating by date", "aria-valuemin": 1,
            "aria-valuemax": activeDays.length}, plot);
        const width = Math.max(200, Math.round(svg.getBoundingClientRect().width));
        const height = 174, left = 38, right = width - 11, top = 12, bottom = height - 23;
        svg.setAttribute("viewBox", [0, 0, width, height].join(" "));
        const times = activeDays.map(([date]) => timestamp(date));
        const earliest = times[0], latest = times[times.length - 1];
        const ratings = series.flatMap(s => s.points.map(([, d]) => d.ratings[s.name]));
        const min = Math.min(...ratings), max = Math.max(...ratings);
        const step = Math.max(25, Math.ceil((max - min) / 4 / 25) * 25);
        const low = Math.floor(min / step) * step;
        const high = Math.max(low + step, Math.ceil(max / step) * step);
        const x = t => latest === earliest ? (left + right) / 2 : left + (t - earliest) / (latest - earliest) * (right - left);
        const y = r => bottom - (r - low) / (high - low) * (bottom - top);
        for (let r = low; r <= high; r += step) {
            svgNode("line", {x1: left, x2: right, y1: y(r), y2: y(r), stroke: "#dce1df"}, svg);
            svgNode("text", {x: left - 6, y: y(r) + 4, "text-anchor": "end"}, svg).textContent = r;
        }
        const ticks = Math.min(width < 400 ? 3 : 5, Math.round((latest - earliest) / dayMs) + 1);
        const axisDate = latest - earliest > 120 * dayMs ? shortMonth : dayMonth;
        for (let i = 0; i < ticks; i++) {
            const t = earliest + Math.round((latest - earliest) / dayMs * i / Math.max(1, ticks - 1)) * dayMs;
            const anchor = ticks === 1 ? "middle" : i === 0 ? "start" : i === ticks - 1 ? "end" : "middle";
            svgNode("text", {x: x(t), y: height - 4, "text-anchor": anchor}, svg).textContent = axisDate.format(t);
        }
        for (const s of series) {
            const points = s.points.map(([date, d]) => [x(timestamp(date)), y(d.ratings[s.name])]);
            svgNode("polyline", {points: points.map(p => p.join(",")).join(" "), fill: "none",
                stroke: modes[s.name], "stroke-width": 1.8, "stroke-linejoin": "round"}, svg);
            if (points.length === 1) svgNode("circle", {cx: points[0][0], cy: points[0][1], r: 3, fill: modes[s.name]}, svg);
        }
        const marker = svgNode("g", {"pointer-events": "none"}, svg);
        svg.setAttribute("aria-describedby", "rating-help");
        const hint = el("p", "chart-instruction", "Point, tap or use ← → to inspect a day.");
        hint.id = "rating-help";
        plot.append(hint);
        const detail = readout("off"); // The slider announces its own value on keyboard navigation.
        let index = activeDays.length - 1;
        function select(i) {
            index = Math.max(0, Math.min(times.length - 1, i));
            const px = x(times[index]), day = activeDays[index][1];
            marker.replaceChildren();
            svgNode("line", {x1: px, x2: px, y1: top, y2: bottom, stroke: "#65727b", "stroke-dasharray": "3 3"}, marker);
            const values = [];
            for (const {name} of series) {
                if (day.ratings[name] === undefined) continue;
                svgNode("circle", {cx: px, cy: y(day.ratings[name]), r: 4, fill: modes[name], stroke: "white"}, marker);
                values.push(title(name) + " " + day.ratings[name]);
            }
            detail.textContent = [fullDate.format(times[index]), ...values].join(" · ");
            svg.setAttribute("aria-valuenow", index + 1);
            svg.setAttribute("aria-valuetext", detail.textContent);
        }
        function point(event) {
            const box = svg.getBoundingClientRect();
            const p = (event.clientX - box.left) * width / box.width;
            const t = earliest + (p - left) / (right - left) * (latest - earliest);
            let lo = 0, hi = times.length - 1;
            while (lo < hi) {
                const mid = Math.floor((lo + hi) / 2);
                if (times[mid] < t) lo = mid + 1;
                else hi = mid;
            }
            select(lo > 0 && t - times[lo - 1] < times[lo] - t ? lo - 1 : lo);
        }
        svg.addEventListener("pointermove", point);
        svg.addEventListener("pointerdown", point);
        svg.addEventListener("keydown", event => {
            const next = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: times.length - 1}[event.key];
            if (next !== undefined) { event.preventDefault(); select(next); }
        });
        select(index);
    }

    function activityChart(focusControl) {
        const head = heading("Games per day · UTC");
        const nav = el("div", "calendar-nav");
        const back = button("←", "Previous month"), next = button("→", "Next month");
        const select = el("select");
        select.setAttribute("aria-label", "Activity month");
        const firstMonth = from.slice(0, 7), lastMonth = lastDate.slice(0, 7);
        const cursor = new Date(timestamp(lastMonth + "-01"));
        while (isoDay(cursor).slice(0, 7) >= firstMonth) {
            select.add(new Option(monthName.format(cursor), isoDay(cursor).slice(0, 7)));
            cursor.setUTCMonth(cursor.getUTCMonth() - 1);
        }
        select.value = selectedMonth;
        back.disabled = selectedMonth === firstMonth;
        next.disabled = selectedMonth === lastMonth;
        function change(value, focus) {
            selectedMonth = value;
            plot.replaceChildren();
            activityChart(focus);
        }
        select.onchange = () => change(select.value, "select");
        back.onclick = () => change(select.options[select.selectedIndex + 1].value, "back");
        next.onclick = () => change(select.options[select.selectedIndex - 1].value, "next");
        nav.append(back, select, next);
        head.append(nav);
        const grid = el("div", "month-grid");
        for (const label of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) grid.append(el("span", "weekday", label));
        const first = timestamp(selectedMonth + "-01");
        const skip = (new Date(first).getUTCDay() + 6) % 7;
        for (let i = 0; i < skip; i++) grid.append(el("span"));
        const cells = new Map();
        for (let t = first; isoDay(t).startsWith(selectedMonth); t += dayMs) {
            const iso = isoDay(t), count = days.get(iso)?.total || 0;
            const cell = button(new Date(t).getUTCDate(), fullDate.format(t) + ", " + count + " games");
            const level = activityLevel(count);
            cell.className = "day-cell";
            cell.style.backgroundColor = heat[level];
            cell.style.color = level >= 4 ? "white" : "#182c30";
            cell.disabled = iso < from || iso > lastDate;
            cell.onclick = () => inspect(iso);
            grid.append(cell);
            if (!cell.disabled) cells.set(iso, cell);
        }
        plot.append(grid);
        const key = el("div", "calendar-key", "Games per day");
        heat.forEach((color, i) => {
            const square = el("i");
            square.style.backgroundColor = color;
            key.append(square, document.createTextNode(["0", "1", "2–3", "4–7", "8+"][i]));
        });
        plot.append(key);
        const detail = readout();
        function inspect(iso) {
            for (const [date, cell] of cells) cell.setAttribute("aria-pressed", date === iso);
            const day = days.get(iso) || record();
            detail.textContent = fullDate.format(timestamp(iso)) + " · " + (day.total ? recordLine(day) : "No games");
        }
        const available = Array.from(cells.keys());
        inspect(available.filter(d => days.has(d)).pop() || available[0]);
        if (focusControl) {
            const target = {back, next, select}[focusControl];
            (target.disabled ? select : target).focus();
        }
    }

    function openingsChart() {
        const head = heading("Opening win rates");
        const grouped = new Map();
        for (const g of filtered) {
            if (!g.opening) continue;
            if (!grouped.has(g.opening)) grouped.set(g.opening, record());
            const item = grouped.get(g.opening);
            item.total++;
            item[g.result]++;
        }
        if (!grouped.size) return empty("No opening data in this selection.");
        const top = Array.from(grouped).sort((a, b) => b[1].total - a[1].total || a[0].localeCompare(b[0])).slice(0, 6);
        const order = el("select");
        order.setAttribute("aria-label", "Order the top openings");
        order.add(new Option("Most played first", "frequency"));
        order.add(new Option("Best win rate first", "rate"));
        order.value = openingOrder;
        head.append(order);
        const list = el("div", "open-list");
        plot.append(list);
        const detail = readout();
        function draw() {
            list.replaceChildren();
            const items = top.slice();
            if (openingOrder === "rate") items.sort((a, b) => b[1].win / b[1].total - a[1].win / a[1].total);
            for (const [name, stats] of items) {
                const pct = stats.win / stats.total;
                const row = button("", name + ", win rate " + pf.format(pct) + ", " + nf.format(stats.total) + " games");
                row.className = "open-row";
                const track = el("span", "rate-track"), bar = el("i");
                bar.style.width = (100 * pct) + "%";
                track.append(bar);
                row.append(el("span", "open-label", name), el("span", "open-value", pf.format(pct)), track);
                row.onclick = () => {
                    for (const b of list.children) b.setAttribute("aria-pressed", b === row);
                    detail.textContent = name + " · " + nf.format(stats.total) + " games · " + recordLine(stats);
                };
                list.append(row);
            }
            list.firstElementChild.click();
        }
        order.onchange = () => { openingOrder = order.value; draw(); };
        draw();
    }

    function resultsChart() {
        heading("Game outcomes", nf.format(filtered.length) + " games");
        const counts = record();
        const white = record();
        for (const g of filtered) {
            counts[g.result]++;
            if (g.color === "white") white[g.result]++;
        }
        const stack = el("div", "result-stack");
        const choices = el("div");
        plot.append(stack, choices);
        const detail = readout(), controls = [];
        function inspect(key) {
            for (const [name, node] of controls) node.setAttribute("aria-pressed", name === key);
            detail.textContent = outcomes[key][0] + " · " + nf.format(white[key]) + " as White · "
                + nf.format(counts[key] - white[key]) + " as Black";
        }
        for (const [key, [label, color]] of Object.entries(outcomes)) {
            const pct = counts[key] / filtered.length;
            const value = nf.format(counts[key]) + " · " + pf.format(pct);
            if (counts[key]) {
                const segment = button("", label + ": " + value);
                segment.style.width = (100 * pct) + "%";
                segment.style.backgroundColor = color;
                segment.onclick = () => inspect(key);
                controls.push([key, segment]);
                stack.append(segment);
            }
            const row = button("");
            row.className = "choice-row";
            row.append(legendItem(label, color), el("span", "", value));
            row.onclick = () => inspect(key);
            controls.push([key, row]);
            choices.append(row);
        }
        inspect("win");
    }

    function render() {
        plot.replaceChildren();
        if (!filtered.length) return empty("No games for this format and period.");
        ({rating: ratingChart, activity: activityChart, openings: openingsChart, results: resultsChart})[view]();
    }

    for (const name of ["all", ...modeNames]) {
        const node = button(name === "all" ? "All formats" : title(name));
        node.setAttribute("aria-pressed", name === mode);
        node.onclick = () => {
            mode = name;
            for (const b of $("#chess-formats").children) b.setAttribute("aria-pressed", b === node);
            applyFilters();
        };
        $("#chess-formats").append(node);
    }
    for (const [i, tab] of tabs.entries()) {
        tab.onclick = () => {
            view = tab.id.slice(4);
            for (const other of tabs) {
                other.setAttribute("aria-selected", other === tab);
                other.tabIndex = other === tab ? 0 : -1;
            }
            plot.setAttribute("aria-labelledby", tab.id);
            render();
        };
        tab.onkeydown = event => {
            const dest = {ArrowLeft: (i + 3) % 4, ArrowRight: (i + 1) % 4, Home: 0, End: 3}[event.key];
            if (dest !== undefined) { event.preventDefault(); tabs[dest].focus(); tabs[dest].click(); }
        };
    }

    function prepareBoards() {
        const section = document.querySelector(".game-strip");
        const track = $(".board-track", section);
        const back = $("#games-back", section), next = $("#games-next", section);
        function updateScroll() {
            const overflow = track.scrollWidth - track.clientWidth;
            $(".strip-controls", section).hidden = overflow <= 2;
            back.disabled = track.scrollLeft < 2;
            next.disabled = track.scrollLeft >= overflow - 2;
        }
        function slide(direction) {
            const card = track.querySelector("article");
            if (!card) return;
            const step = card.getBoundingClientRect().width + parseFloat(getComputedStyle(track).columnGap);
            track.scrollBy({left: direction * step * Math.max(1, Math.round(track.clientWidth / step)),
                behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
        }
        back.onclick = () => slide(-1);
        next.onclick = () => slide(1);
        track.addEventListener("scroll", updateScroll, {passive: true});
        new ResizeObserver(updateScroll).observe(track);
        updateScroll();
        const dialog = $("#board-detail", section);
        if (typeof dialog.showModal !== "function") return;
        for (const control of section.querySelectorAll(".board-zoom")) {
            control.hidden = false;
            control.onclick = () => {
                const card = control.closest("article"), source = $("img", card);
                $("h2", dialog).textContent = $("h3", card).textContent;
                const img = $("img", dialog);
                img.src = source.src;
                img.alt = source.alt;
                $(".dialog-result", dialog).textContent = $(".board-result", card).textContent + " · " + $(".board-meta", card).textContent;
                $(".dialog-link", dialog).href = $(".game-link", card).href;
                dialog.showModal();
            };
        }
        $("button", dialog).onclick = () => dialog.close();
    }

    document.getElementById("archive-count").textContent = nf.format(games.length);
    $("#chess-period").onchange = applyFilters;
    root.hidden = false;
    applyFilters();
    prepareBoards();
    let lastWidth = plot.clientWidth;
    new ResizeObserver(() => {
        if (plot.clientWidth !== lastWidth && view === "rating") render();
        lastWidth = plot.clientWidth;
    }).observe(plot);
})();
