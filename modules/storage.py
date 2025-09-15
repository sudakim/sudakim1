# modules/storage.py
from __future__ import annotations
import streamlit as st
import json, os
from datetime import datetime
from . import github_store

STORE_PATH = "data_store.json"
CURRENT_KEYS = ["daily_contents", "content_props", "schedules", "upload_status"]
LEGACY_MAP = {
    "contents": "daily_contents",
    "props": "content_props",
    "schedules": "schedules",
    "upload_status": "upload_status",
    "contents_by_date": "daily_contents",
    "props_by_content": "content_props",
    "timeline_by_date": "schedules",
    "status_by_content": "upload_status",
}

def _ensure_defaults():
    st.session_state.setdefault("daily_contents", {})
    st.session_state.setdefault("content_props", {})
    st.session_state.setdefault("schedules", {})
    st.session_state.setdefault("upload_status", {})
    st.session_state.setdefault("_autosave", True)
    st.session_state.setdefault("_last_saved", None)
    st.session_state.setdefault("_storage_source", None)

def _hydrate(data: dict):
    if not isinstance(data, dict):
        return
    for k in CURRENT_KEYS:
        if k in data:
            st.session_state[k] = data[k]
    for old, new in LEGACY_MAP.items():
        if old in data and not st.session_state.get(new):
            st.session_state[new] = data[old]
    st.session_state["_last_saved"] = data.get("_last_saved")

def load_state():
    _ensure_defaults()

    # A. Gist
    try:
        if hasattr(github_store, "gist_load"):
            g = github_store.gist_load()
            if g:
                _hydrate(g)
                st.session_state["_storage_source"] = "gist"
                return
    except Exception as e:
        st.sidebar.warning(f"Gist 로드 실패: {e}")

    # B. Local
    if os.path.exists(STORE_PATH):
        try:
            with open(STORE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            _hydrate(data)
            st.session_state["_storage_source"] = "local"
            return
        except Exception as e:
            st.sidebar.warning(f"Local 로드 실패: {e}")

def _collect_payload() -> dict:
    """세션 상태에서 저장할 데이터 수집 - 유효성 검증 포함"""
    try:
        # 기본값 설정으로 None 방지
        daily_contents = st.session_state.get("daily_contents", {}) or {}
        content_props = st.session_state.get("content_props", {}) or {}
        schedules = st.session_state.get("schedules", {}) or {}
        upload_status = st.session_state.get("upload_status", {}) or {}
        
        # 데이터 타입 검증 및 정리
        if not isinstance(daily_contents, dict):
            daily_contents = {}
        if not isinstance(content_props, dict):
            content_props = {}
        if not isinstance(schedules, dict):
            schedules = {}
        if not isinstance(upload_status, dict):
            upload_status = {}
            
        return {
            "daily_contents": daily_contents,
            "content_props": content_props,
            "schedules": schedules,
            "upload_status": upload_status,
            "_last_saved": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    except Exception as e:
        st.error(f"데이터 수집 중 오류 발생: {e}")
        # 안전한 기본값 반환
        return {
            "daily_contents": {},
            "content_props": {},
            "schedules": {},
            "upload_status": {},
            "_last_saved": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

def save_state():
    """저장 실행 - 성공시 True, 실패시 False 반환"""
    _ensure_defaults()
    payload = _collect_payload()

    ok = False
    error_msg = None

    # A. Gist 저장 시도
    if st.session_state.get("_storage_source") == "gist" and hasattr(github_store, "gist_save"):
        try:
            ok = github_store.gist_save(payload)
        except Exception as e:
            error_msg = f"Gist 저장 실패: {e}"
            st.sidebar.error(error_msg)

    # B. 백업으로 Gist 저장 시도 (A가 실패했거나, 소스가 local인 경우)
    if not ok and hasattr(github_store, "gist_save"):
        try:
            if github_store.gist_save(payload):
                ok = True
                st.session_state["_storage_source"] = "gist"
        except Exception as e:
            if not error_msg:
                error_msg = f"백업 Gist 저장 실패: {e}"

    # C. 로컬 저장 시도 (Gist가 실패한 경우)
    if not ok:
        try:
            with open(STORE_PATH, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            ok = True
            st.session_state["_storage_source"] = "local"
        except Exception as e:
            error_msg = f"로컬 저장 실패: {e}"
            st.sidebar.error(error_msg)

    if ok:
        st.session_state["_last_saved"] = payload["_last_saved"]
        return True
    else:
        if error_msg:
            st.sidebar.error(f"저장 실패: {error_msg}")
        return False

def autosave_maybe():
    """자동 저장 실행 - 성공/실패 상태를 반환"""
    if st.session_state.get("_autosave", True):
        try:
            save_state()
            return True
        except Exception as e:
            # 자동 저장 실패시 sidebar에 경고 표시
            st.sidebar.warning(f"자동 저장 실패: {e}")
            return False
    return True
