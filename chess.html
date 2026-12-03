---
layout: default
title: Chess
permalink: /chess/
---

<link rel="stylesheet" href="{{ '/assets/css/chess-insights.css' | relative_url }}">

{% assign stats = site.data.chess.stats %}
<div class="chess-page">
  <h1>Chess</h1>
  <p class="chess-intro">My games on <a href="https://www.chess.com/member/namelessenko">Chess.com</a>.</p>

  {% if site.data.chess.games.size > 0 %}
  <p class="archive-line"><strong id="archive-count">{{ stats.total }}</strong> games · Last game <time datetime="{{ stats.last_game }}">{{ stats.last_game | date: "%d %b %Y" }}</time></p>
  <section class="insights" id="chess-insights" aria-label="Interactive game statistics" hidden>
    <div class="insight-toolbar">
      <div class="format-switch" role="group" aria-label="Time control" id="chess-formats"></div>
      <select id="chess-period" aria-label="Period ending with the latest archived game">
        <option value="0">All time</option><option value="365">Last year</option>
        <option value="90">Last 90 days</option><option value="30">Last 30 days</option>
      </select>
    </div>
    <div class="insight-frame">
      <div class="insight-tabs" role="tablist" aria-label="Chart">
        <button type="button" role="tab" id="tab-rating" aria-controls="chess-plot" aria-selected="true">Rating</button>
        <button type="button" role="tab" id="tab-activity" aria-controls="chess-plot" aria-selected="false" tabindex="-1">Activity</button>
        <button type="button" role="tab" id="tab-openings" aria-controls="chess-plot" aria-selected="false" tabindex="-1">Openings</button>
        <button type="button" role="tab" id="tab-results" aria-controls="chess-plot" aria-selected="false" tabindex="-1">Results</button>
      </div>
      <div id="chess-plot" class="insight-plot" role="tabpanel" aria-labelledby="tab-rating"></div>
    </div>
  </section>
  <details class="mode-summary">
    <summary>All-time record by format</summary>
    <div class="mode-scroll" tabindex="0" role="region" aria-label="All-time results and ratings">
      <table>
        <thead><tr><th>Format</th><th>Games</th><th>Wins</th><th>Draws</th><th>Losses</th><th>Latest</th><th>Peak</th></tr></thead>
        <tbody>
        {% for mode in stats.by_mode %}
          <tr><th scope="row">{{ mode.name | capitalize }}</th><td>{{ mode.total }}</td><td>{{ mode.win }}</td><td>{{ mode.draw }}</td><td>{{ mode.loss }}</td><td>{{ mode.latest_rating | default: '—' }}</td><td>{{ mode.peak_rating | default: '—' }}</td></tr>
        {% endfor %}
        </tbody>
      </table>
    </div>
  </details>
  <noscript><p>Enable JavaScript to explore the charts.</p></noscript>

  <section class="game-strip" aria-labelledby="recent-heading">
    <div class="strip-heading"><h2 id="recent-heading">Recent games</h2>
      <div class="strip-controls" hidden>
        <button type="button" id="games-back" aria-label="Show newer games">←</button>
        <button type="button" id="games-next" aria-label="Show older games">→</button>
      </div>
    </div>
    <div class="board-track" tabindex="0" aria-label="Recent games, newest first">
      {% assign recent = site.data.chess.recent %}
      {% unless recent %}{% assign recent = site.data.chess.games | slice: 0, 10 %}{% endunless %}
      {% for game in recent %}
      <article class="board-card">
        <div class="board-thumb">
          <a class="game-link" href="{{ game.url | escape }}" aria-label="Review the game against {{ game.opponent | escape }} on Chess.com">
            {% if game.board %}
            <img src="{{ game.board | relative_url }}" width="320" height="320" loading="lazy"
                 alt="Final position against {{ game.opponent | escape }}, with {{ game.color | escape }} at the bottom.">
            {% else %}<span class="missing-position">Position unavailable</span>{% endif %}
          </a>
          {% if game.board %}<button type="button" class="board-zoom" hidden aria-label="Enlarge board against {{ game.opponent | escape }}" title="Enlarge board"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 6V2h4m4 0h4v4m0 4v4h-4m-4 0H2v-4"/></svg></button>{% endif %}
        </div>
        <h3><a href="{{ game.url | escape }}">vs. {{ game.opponent | escape }}</a></h3>
        <p class="board-result outcome-{{ game.outcome | escape }}">{% case game.outcome %}{% when 'win' %}Won{% when 'loss' %}Lost{% else %}Draw{% endcase %} {{ game.reason | escape }}</p>
        <p class="board-meta"><time datetime="{{ game.date }}">{{ game.date | date: "%d %b %Y" }}</time> · {{ game.mode | capitalize }} · {{ game.color | capitalize }}</p>
      </article>
      {% endfor %}
    </div>
    <dialog id="board-detail" aria-labelledby="board-title">
      <div class="dialog-heading"><h2 id="board-title"></h2><button type="button" aria-label="Close board">×</button></div>
      <img alt="" width="360" height="360">
      <p class="dialog-result"></p><a class="dialog-link">Review on Chess.com ↗</a>
    </dialog>
  </section>

  {% capture chart_rows %}[{% for g in site.data.chess.games %}[{{ g.date | jsonify }},{{ g.mode | jsonify }},{{ g.color | jsonify }},{{ g.outcome | jsonify }},{% if g.rated and g.rating %}{{ g.rating | jsonify }}{% else %}null{% endif %},{{ g.opening | jsonify }}]{% unless forloop.last %},{% endunless %}{% endfor %}]{% endcapture %}
  <script type="application/json" id="chess-chart-data">{{ chart_rows | replace: '<', '\u003c' }}</script>
  <script defer src="{{ '/assets/js/chess-insights.js' | relative_url }}"></script>
  {% else %}
  <p>No games have been imported yet.</p>
  {% endif %}
</div>
