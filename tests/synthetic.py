"""
테스트 전용 "합성(가짜) 데이터" 생성기.

⚠️ 실제 스레드 데이터가 아닙니다. 코드가 의도대로 동작하는지 확인하려고
일부러 패턴을 심어 둔 데이터입니다(확산글: 짧은 첫 줄 + 숫자 훅 + 목록 + 마무리 질문).
이 데이터로 나온 분석 결과를 실제 인사이트로 해석하면 안 됩니다.
"""

from __future__ import annotations

import random

import pandas as pd

VIRAL_TEMPLATES = [
    "{n}년 동안 배운 것\n\n1. {a}\n2. {b}\n3. {c}\n\n여러분은 어떤 걸 배웠나요?",
    "{n}가지만 기억하세요\n\n• {a}\n• {b}\n• {c}\n\n하나 더 추가한다면?",
    "{n}개월 만에 바뀐 습관\n\n1. {a}\n2. {b}\n\n하지만 제일 중요한 건 {c}였어요. 당신은요?",
]
NORMAL_TEMPLATES = [
    "오늘은 요즘 제가 생각하고 있는 것들에 대해서 이야기를 좀 해보려고 합니다 {a} 그리고 {b}에 대해서도요. {c}",
    "요즘 날씨가 많이 추워졌는데 다들 건강 잘 챙기고 계신지 모르겠네요. 저는 {a} 하면서 지내고 있어요. {b}",
    "이번 주에 있었던 일을 정리해 보면 {a}, {b}, 그리고 {c} 정도가 기억에 남는 것 같다. 별일 없는 한 주였다.",
]
PHRASES = ["아침 루틴 만들기", "작은 목표부터 시작하기", "기록하는 습관", "거절하는 연습",
           "운동 30분", "잠 일찍 자기", "독서 메모", "지출 점검"]


def make_posts(n_viral: int = 14, n_normal: int = 26, seed: int = 7) -> pd.DataFrame:
    """패턴이 심어진 합성 게시물 DataFrame(한글 헤더)을 만듭니다."""
    rng = random.Random(seed)
    rows = []

    def fill(tpl: str) -> str:
        a, b, c = rng.sample(PHRASES, 3)
        return tpl.format(n=rng.randint(2, 10), a=a, b=b, c=c)

    for i in range(n_viral):
        rows.append({
            "본문": fill(VIRAL_TEMPLATES[i % len(VIRAL_TEMPLATES)]),
            "리포스트": rng.randint(6, 40), "공유": rng.randint(5, 30),
            "좋아요": rng.randint(100, 900), "팔로워수": rng.randint(800, 3000),
        })
    for i in range(n_normal):
        rows.append({
            "본문": fill(NORMAL_TEMPLATES[i % len(NORMAL_TEMPLATES)]),
            "리포스트": rng.randint(0, 4), "공유": rng.randint(0, 4),
            "좋아요": rng.randint(5, 120), "팔로워수": rng.randint(800, 3000),
        })

    df = pd.DataFrame(rows)
    df.insert(0, "게시물ID", [f"S{i + 1:03d}" for i in range(len(df))])
    df["조회수"] = [f"{rng.randint(1, 30) / 10:.1f}만" for _ in range(len(df))]  # "1.2만" 형식 테스트
    return df
