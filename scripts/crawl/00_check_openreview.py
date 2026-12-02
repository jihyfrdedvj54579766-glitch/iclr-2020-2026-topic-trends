
# -*- coding: utf-8 -*-
"""
检查 ICLR 2020-2026 的 OpenReview 数据源。

功能：
1. 登录 OpenReview API V2
2. 检查各年度会议域名
3. 发现 Submission / Review / Decision 等 Invitation
4. 测试 Submission Invitation 查询
5. 测试 venueid 查询
6. 保存 JSON 检查报告

注意：
本脚本只进行小规模查询，不下载全部论文，不修改原项目数据。
"""

from __future__ import annotations

import getpass
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import openreview.api


# ============================================================
# 1. 路径和基本配置
# ============================================================

# 当前脚本位于 research_2020_2026/scripts/
# parents[1] 就是 research_2020_2026
PROJECT_ROOT = Path(__file__).resolve().parents[1]

LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

OPENREVIEW_API_BASE = "https://api2.openreview.net"

YEARS = list(range(2020, 2027))

# 每次只取一条样本，利用 with_count 尝试取得总数量
SAMPLE_LIMIT = 1

MAX_RETRIES = 3


# ============================================================
# 2. 通用辅助函数
# ============================================================

def get_value(obj: Any, key: str, default=None):
    """兼容 OpenReview 对象和字典。"""
    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def get_invitation_id(invitation: Any) -> str:
    """取得 Invitation ID。"""
    value = get_value(invitation, "id", "")
    return str(value or "")


def retry_call(func, description: str):
    """
    对临时网络错误进行有限次数重试。

    不会无限重试。
    """
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return func()

        except Exception as exc:
            last_error = exc
            message = str(exc).lower()

            # 登录、权限、Challenge 错误不应该反复重试
            if (
                "403" in message
                or "401" in message
                or "challenge" in message
                or "permission" in message
            ):
                raise

            if attempt < MAX_RETRIES:
                wait_seconds = 2 ** attempt

                print(
                    f"  {description}失败：{exc}\n"
                    f"  等待 {wait_seconds} 秒后重试 "
                    f"({attempt}/{MAX_RETRIES})"
                )

                time.sleep(wait_seconds)

    raise RuntimeError(
        f"{description}连续失败，最后一次错误：{last_error}"
    )


def classify_invitation(invitation_id: str) -> str:
    """根据 Invitation ID 的末尾判断类型。"""

    name = invitation_id.rsplit("/-/", 1)[-1]

    if "Submission" in name:
        return "Submission"

    if "Official_Review" in name:
        return "Official_Review"

    if "Review" in name:
        return "Review"

    if "Meta_Review" in name:
        return "Meta_Review"

    if "Decision" in name:
        return "Decision"

    if "Rebuttal" in name:
        return "Rebuttal"

    return "Other"


def is_base_submission_invitation(invitation_id: str) -> bool:
    """
    识别会议级别的投稿 Invitation。

    不把 Submission1/-/Official_Review 等逐篇邀请
    错误地当成会议级 Submission Invitation。
    """

    return bool(
        re.search(
            r"/-/[^/]*Submission$",
            invitation_id,
            flags=re.IGNORECASE,
        )
    )


def query_count(client, invitation_id=None, conference_id=None):
    """
    只查询最多一条样本，同时尝试获取总记录数。

    返回：
    {
        "success": True/False,
        "count": 总数或 None,
        "sample_count": 实际返回的样本数量,
        "error": 错误信息
    }
    """

    try:
        if invitation_id:
            result = retry_call(
                lambda: client.get_notes(
                    invitation=invitation_id,
                    limit=SAMPLE_LIMIT,
                    with_count=True,
                ),
                f"查询 Invitation {invitation_id}",
            )

        elif conference_id:
            result = retry_call(
                lambda: client.get_notes(
                    content={"venueid": conference_id},
                    limit=SAMPLE_LIMIT,
                    with_count=True,
                ),
                f"查询 venueid {conference_id}",
            )

        else:
            raise ValueError("必须提供 invitation_id 或 conference_id")

        # OpenReview V2 的 with_count=True 通常返回
        # (notes, total_count)
        if isinstance(result, tuple) and len(result) == 2:
            notes, total_count = result

            return {
                "success": True,
                "count": int(total_count),
                "sample_count": len(notes),
                "error": None,
            }

        # 兼容没有返回 count 的情况
        return {
            "success": True,
            "count": None,
            "sample_count": len(result),
            "error": "接口没有返回总数，仅取得样本。",
        }

    except Exception as exc:
        return {
            "success": False,
            "count": None,
            "sample_count": 0,
            "error": str(exc),
        }


# ============================================================
# 3. 检查单个年份
# ============================================================

def check_one_year(client, year: int) -> dict:
    conference_id = f"ICLR.cc/{year}/Conference"

    print()
    print("=" * 65)
    print(f"正在检查 ICLR {year}")
    print(f"Conference ID: {conference_id}")
    print("=" * 65)

    result = {
        "year": year,
        "conference_id": conference_id,
        "group_accessible": False,
        "group_error": None,
        "invitations_accessible": False,
        "invitation_error": None,
        "submission_invitations": [],
        "review_related_invitations": [],
        "invitation_query_results": [],
        "venueid_query": None,
    }

    # --------------------------------------------------------
    # A. 检查会议域名 / Group
    # --------------------------------------------------------

    try:
        group = retry_call(
            lambda: client.get_group(conference_id),
            f"读取 {conference_id} Group",
        )

        result["group_accessible"] = group is not None

        print("会议 Group：可以读取")

    except Exception as exc:
        result["group_error"] = str(exc)

        print(f"会议 Group：读取失败：{exc}")

    # --------------------------------------------------------
    # B. 发现该会议域名下的 Invitations
    # --------------------------------------------------------

    invitations = []

    try:
        invitations = retry_call(
            lambda: client.get_all_invitations(
                prefix=conference_id
            ),
            f"读取 {conference_id} Invitations",
        )

        result["invitations_accessible"] = True

        print(f"发现 Invitation 数量：{len(invitations)}")

    except Exception as exc:
        result["invitation_error"] = str(exc)

        print(f"Invitation 查询失败：{exc}")

    invitation_ids = sorted(
        {
            get_invitation_id(inv)
            for inv in invitations
            if get_invitation_id(inv)
        }
    )

    # 只保留会议级 Submission Invitation
    submission_ids = [
        invitation_id
        for invitation_id in invitation_ids
        if is_base_submission_invitation(invitation_id)
    ]

    result["submission_invitations"] = submission_ids

    # 记录与评审、决定有关的 Invitation
    review_ids = [
        invitation_id
        for invitation_id in invitation_ids
        if classify_invitation(invitation_id)
        in {
            "Official_Review",
            "Review",
            "Meta_Review",
            "Decision",
            "Rebuttal",
        }
    ]

    result["review_related_invitations"] = review_ids

    print("会议级 Submission Invitation：")

    if submission_ids:
        for invitation_id in submission_ids:
            print(f"  - {invitation_id}")
    else:
        print("  没有发现符合规则的会议级 Submission Invitation")

    print("评审/决定相关 Invitation 数量：", len(review_ids))

    # --------------------------------------------------------
    # C. 测试每一个 Submission Invitation
    # --------------------------------------------------------

    for invitation_id in submission_ids:
        print(f"\n测试投稿查询：{invitation_id}")

        query_result = query_count(
            client,
            invitation_id=invitation_id,
        )

        result["invitation_query_results"].append(
            {
                "invitation_id": invitation_id,
                **query_result,
            }
        )

        if query_result["success"]:
            print(
                "  查询成功，"
                f"总数：{query_result['count']}"
            )
        else:
            print(f"  查询失败：{query_result['error']}")

    # --------------------------------------------------------
    # D. 测试 venueid 查询
    # --------------------------------------------------------

    print(f"\n测试 venueid 查询：{conference_id}")

    venue_result = query_count(
        client,
        conference_id=conference_id,
    )

    result["venueid_query"] = venue_result

    if venue_result["success"]:
        print(
            "  查询成功，"
            f"总数：{venue_result['count']}"
        )
    else:
        print(f"  查询失败：{venue_result['error']}")

    # --------------------------------------------------------
    # E. 给出初步状态
    # --------------------------------------------------------

    invitation_has_data = any(
        item["success"] and item["count"] is not None
        and item["count"] > 0
        for item in result["invitation_query_results"]
    )

    venue_has_data = (
        venue_result["success"]
        and venue_result["count"] is not None
        and venue_result["count"] > 0
    )

    result["preliminary_status"] = (
        "HAS_SUBMISSION_DATA"
        if invitation_has_data or venue_has_data
        else "NEEDS_MANUAL_CHECK"
    )

    print(
        "\n本年度初步状态：",
        result["preliminary_status"],
    )

    return result


# ============================================================
# 4. 登录 OpenReview
# ============================================================

def login():
    print("=" * 65)
    print("ICLR 2020-2026 OpenReview 数据源检查")
    print("=" * 65)

    username = os.getenv("OPENREVIEW_USERNAME", "").strip()
    password = os.getenv("OPENREVIEW_PASSWORD", "")

    if not username:
        username = input("请输入 OpenReview 注册邮箱：").strip()

    if not password:
        password = getpass.getpass(
            "请输入 OpenReview 密码（输入时不会显示）："
        )

    if not username or not password:
        raise RuntimeError("邮箱或密码为空，无法登录。")

    try:
        client = openreview.api.OpenReviewClient(
            baseurl=OPENREVIEW_API_BASE,
            username=username,
            password=password,
        )

        print("\nOpenReview API V2 登录成功。")

        return client

    except Exception as exc:
        message = str(exc).lower()

        if (
            "403" in message
            or "401" in message
            or "challenge" in message
        ):
            raise RuntimeError(
                "OpenReview 登录或访问验证失败。\n"
                "请确认账号已激活，并且能够正常登录 OpenReview 网页。\n"
                f"原始错误：{exc}"
            ) from exc

        raise RuntimeError(
            f"OpenReview 客户端初始化失败：{exc}"
        ) from exc

    finally:
        # 尽量清空局部密码变量
        password = ""


# ============================================================
# 5. 主程序
# ============================================================

def main():
    client = login()

    all_results = []

    for year in YEARS:
        try:
            result = check_one_year(client, year)
            all_results.append(result)

        except Exception as exc:
            print(f"\nICLR {year} 检查过程中发生错误：{exc}")

            all_results.append(
                {
                    "year": year,
                    "conference_id": f"ICLR.cc/{year}/Conference",
                    "preliminary_status": "CHECK_ERROR",
                    "error": str(exc),
                }
            )

    # --------------------------------------------------------
    # 保存 JSON 报告
    # --------------------------------------------------------

    report = {
        "checked_at": datetime.now().isoformat(
            timespec="seconds"
        ),
        "api_base": OPENREVIEW_API_BASE,
        "years": YEARS,
        "results": all_results,
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_path = (
        LOG_DIR
        / f"openreview_source_check_{timestamp}.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2,
        )

    # --------------------------------------------------------
    # 输出年度汇总
    # --------------------------------------------------------

    print()
    print("=" * 75)
    print("七年 OpenReview 数据源检查汇总")
    print("=" * 75)

    print(
        f"{'年份':<10}"
        f"{'Group':<12}"
        f"{'Submission Invitation':<25}"
        f"{'venueid 总数':<15}"
        f"{'初步状态'}"
    )

    for item in all_results:
        year = item.get("year", "未知")

        group_status = (
            "成功"
            if item.get("group_accessible")
            else "失败"
        )

        submission_count = len(
            item.get("submission_invitations", [])
        )

        venue_result = item.get("venueid_query") or {}
        venue_count = venue_result.get("count")

        venue_count_text = (
            str(venue_count)
            if venue_count is not None
            else "未知"
        )

        status = item.get(
            "preliminary_status",
            "CHECK_ERROR",
        )

        print(
            f"{str(year):<10}"
            f"{group_status:<12}"
            f"{submission_count:<25}"
            f"{venue_count_text:<15}"
            f"{status}"
        )

    print()
    print("检查报告已保存：")
    print(output_path)

    print()
    print("本次检查没有下载全部投稿，也没有修改原项目数据。")


if __name__ == "__main__":
    main()
