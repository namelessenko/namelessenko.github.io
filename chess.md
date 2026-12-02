---
layout: default
title: Chess
permalink: /chess/
---

{% assign stats = site.data.chess.stats %}

# Chess

My games on [Chess.com](https://www.chess.com/member/namelessenko).

{% if site.data.chess.games.size > 0 %}
<div class="chess-dashboard">
  <p class="chess-dateline">{{ stats.total }} games · Last game <time datetime="{{ stats.last_game }}">{{ stats.last_game | date: "%d %b %Y" }}</time></p>

  <h2>By time control</h2>
  <div class="chess-table-scroll" tabindex="0" role="region" aria-label="Results and ratings by time control">
    <table>
      <thead><tr><th scope="col">Format</th><th scope="col">Games</th><th scope="col">Wins</th><th scope="col">Draws</th><th scope="col">Losses</th><th scope="col">Latest rating</th><th scope="col">Peak rating</th></tr></thead>
      <tbody>
      {% for mode in stats.by_mode %}
        <tr><th scope="row">{{ mode.name | capitalize }}</th><td>{{ mode.total }}</td><td>{{ mode.win }}</td><td>{{ mode.draw }}</td><td>{{ mode.loss }}</td><td>{{ mode.latest_rating | default: '—' }}</td><td>{{ mode.peak_rating | default: '—' }}</td></tr>
      {% endfor %}
      </tbody>
    </table>
  </div>

  <h2>Rating history</h2>
  <p>The closing rating for each day I played a rated game, by time control.</p>
  <img src="{{ '/assets/chess/rating.svg' | relative_url }}" alt="Daily closing ratings over time. Latest and peak ratings appear in the table above.">

  <h2>Activity</h2>
  <p>Games finished per day in UTC over the 52 weeks ending {{ stats.last_game | date: "%d %b %Y" }}.</p>
  <img src="{{ '/assets/chess/activity.svg' | relative_url }}" alt="Calendar heatmap of daily game counts. Darker squares mark days with more games.">

  <h2>Openings</h2>
  <p>Win rate for my most-played openings. The counts show wins out of games with that opening.</p>
  <img src="{{ '/assets/chess/openings.svg' | relative_url }}" alt="{% for op in stats.top_openings %}{{ op.name | escape }}, {{ op.wins }} wins in {{ op.games }} games. {% else %}No opening data available.{% endfor %}">

  <h2>Results</h2>
  <img src="{{ '/assets/chess/results.svg' | relative_url }}" alt="{{ stats.results.win }} wins, {{ stats.results.draw }} draws and {{ stats.results.loss }} losses across all standard games.">

  <h2>Recent games</h2>
  <div class="recent-boards">
    {% assign recent = site.data.chess.recent | default: site.data.chess.games %}
    {% for game in recent limit:10 %}
    <article class="recent-game">
      <a href="{{ game.url | escape }}">
        {% if game.board %}
        <img src="{{ game.board | relative_url }}" width="320" height="320" loading="lazy"
             alt="Final position against {{ game.opponent | escape }}, with {{ game.color | escape }} at the bottom.">
        {% else %}
        <span class="board-unavailable">Final position unavailable</span>
        {% endif %}
        <h3>vs. {{ game.opponent | escape }}</h3>
      </a>
      <p class="game-result game-result-{{ game.outcome | escape }}">{% case game.outcome %}{% when 'win' %}Won{% when 'loss' %}Lost{% else %}Draw{% endcase %}{% if game.reason %} {{ game.reason | escape }}{% endif %}</p>
      <p class="game-details"><time datetime="{{ game.date }}">{{ game.date | date: "%d %b %Y" }}</time> · {{ game.mode | capitalize }} · {{ game.color | capitalize }}</p>
    </article>
    {% endfor %}
  </div>
</div>
{% else %}
No games have been imported yet. The first import will add my rating history, daily activity, openings and results.
{% endif %}
