#!/usr/bin/env python3
"""
Диагностика по двум распознанным каналам звонка — ускоряет ручную проверку.

Не заменяет итоговую оценку по чек-листу (это требует смыслового разбора),
но автоматически считает то, что раньше считалось вручную и было источником
ошибок:
  - какой канал — оператор (по ключевым словам приветствия);
  - подряд идущие реплики одного канала длиннее 4 "предложений" без ответа
    второго канала (кандидаты в нарушение "монолог");
  - паузы > 40 сек в обоих каналах сразу (кандидаты в "удержание");
  - аномально длинные сегменты (>12 сек на один сегмент) — это почти всегда
    не реальная речь, а галлюцинация faster-whisper поверх тишины/музыки на
    удержании (VAD иногда не режет такой кусок). Такой баг напрямую привёл
    к ошибке в разборе Королёвой 79059912060: на канале клиента появился
    сегмент 332.0–493.5 (161 сек!) с текстом "Ну, ближе и мироборин." — это
    замаскировало реальную тишину и визуально "склеило" удержание оператора
    в один сплошной монолог. Такие сегменты печатаются отдельно и не
    участвуют в подсчёте серий/пауз.

Использование:
  PYTHONPATH=/home/user/workspace/.pylibs python3 tools/analyze_channels.py \
      transcripts/ИМЯ__left.json transcripts/ИМЯ__right.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

GREETING_HINTS = ("добрый день", "добрый вечер", "доброе утро",
                   "московские кварталы", "московский квартал")
SENTENCE_SPLIT = re.compile(r"[.!?]+")
MAX_PLAUSIBLE_SEGMENT_SEC = 12.0


def load(path: str):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("segments", [])


def split_suspicious(segs):
    clean, suspicious = [], []
    for s in segs:
        if (s["end"] - s["start"]) > MAX_PLAUSIBLE_SEGMENT_SEC:
            suspicious.append(s)
        else:
            clean.append(s)
    return clean, suspicious


def count_sentences(text: str) -> int:
    parts = [p for p in SENTENCE_SPLIT.split(text) if p.strip()]
    return max(1, len(parts))


def fmt(t: float) -> str:
    m = int(t // 60)
    s = t % 60
    return f"{m:02d}:{s:05.2f}"


def guess_operator(left_segs, right_segs) -> str:
    for segs, label in ((left_segs, "left"), (right_segs, "right")):
        for s in segs[:5]:
            low = s["text"].lower()
            if any(h in low for h in GREETING_HINTS):
                return label
    return "left"  # по умолчанию, если не нашли явного приветствия


def main():
    left_path, right_path = sys.argv[1], sys.argv[2]
    left_raw = load(left_path)
    right_raw = load(right_path)

    operator_side = guess_operator(left_raw, right_raw)
    client_side = "right" if operator_side == "left" else "left"
    print(f"Оператор: канал {operator_side} | Клиент: канал {client_side}")
    op_raw = left_raw if operator_side == "left" else right_raw
    cl_raw = right_raw if operator_side == "left" else left_raw
    if op_raw:
        print(f"Первая реплика оператора: {op_raw[0]['text']!r}")

    op_segs, op_bad = split_suspicious(op_raw)
    cl_segs, cl_bad = split_suspicious(cl_raw)

    if op_bad or cl_bad:
        print("\n== ПОДОЗРИТЕЛЬНЫЕ сегменты (>12 сек, вероятно галлюцинация "
              "ASR поверх тишины/удержания — НЕ учтены ниже) ==")
        for s in op_bad:
            print(f"  [оператор] {fmt(s['start'])}-{fmt(s['end'])} "
                  f"({s['end']-s['start']:.0f} сек): {s['text']!r}")
        for s in cl_bad:
            print(f"  [клиент]   {fmt(s['start'])}-{fmt(s['end'])} "
                  f"({s['end']-s['start']:.0f} сек): {s['text']!r}")

    items = []
    for s in op_segs:
        items.append((s["start"], s["end"], "OP", s["text"]))
    for s in cl_segs:
        items.append((s["start"], s["end"], "CL", s["text"]))
    items.sort()

    print("\n== Кандидаты в монолог (>4 предложений подряд без ответа; "
          "после фильтра подозрительных сегментов) ==")
    MAX_GAP_WITHIN_RUN_SEC = 10.0
    run_speaker, run_start, run_end, run_sent = None, None, None, 0

    def flush_run():
        if run_speaker == "OP" and run_sent > 4:
            print(f"  {fmt(run_start)}-{fmt(run_end)} "
                  f"({run_end - run_start:.0f} сек, ~{run_sent} предл.)")

    for start, end, who, text in items:
        gap_too_big = run_end is not None and (start - run_end) > MAX_GAP_WITHIN_RUN_SEC
        if who == run_speaker and not gap_too_big:
            run_end = end
            run_sent += count_sentences(text)
        else:
            flush_run()
            run_speaker, run_start, run_end = who, start, end
            run_sent = count_sentences(text)
    flush_run()

    print("\n== Паузы >40 сек в обоих каналах (вероятное удержание; "
          "после фильтра подозрительных сегментов) ==")
    timeline = sorted(items, key=lambda x: x[0])
    for i in range(1, len(timeline)):
        gap_start = timeline[i - 1][1]
        gap_end = timeline[i][0]
        if gap_end - gap_start > 40:
            print(f"  {fmt(gap_start)}-{fmt(gap_end)} "
                  f"({gap_end - gap_start:.0f} сек)")


if __name__ == "__main__":
    main()
