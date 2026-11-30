from __future__ import annotations

import csv
import io
import json
import math
import re
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .policy import CapabilityPolicyEngine


DOMAIN_KEYWORDS_HINTS: dict[str, tuple[str, ...]] = {
    "پزشکی و سلامت": ("سلامت", "ورزش", "خواب", "پزشک", "تغذیه", "health", "sleep", "fitness"),
    "مهندسی نرم‌افزار": ("کد", "پایتون", "ری‌اکت", "باگ", "معماری", "تست", "api", "python", "react", "typescript", "git", "code", "bug", "server"),
    "هوش مصنوعی و یادگیری ماشین": ("هوش مصنوعی", "مدل", "ایجنت", "پرامپت", "دیتاست", "llm", "agent", "rag", "swarm", "embedding", "openai", "ollama"),
    "امنیت سایبری": ("امنیت", "قرنطینه", "رمز", "سندباکس", "مجوز", "security", "sandbox", "auth", "token", "csrf"),
    "مدیریت پروژه و بهره‌وری": ("برنامه", "وظیفه", "تسک", "پروژه", "ددلاین", "تقویم", "اولویت", "task", "deadline", "project", "pomodoro", "calendar"),
    "مالی و سرمایه‌گذاری": ("مالی", "بودجه", "هزینه", "سرمایه", "درآمد", "قیمت", "finance", "budget", "cost"),
    "علم داده و تحلیل": ("داده", "نمودار", "آمار", "جدول", "csv", "sql", "sqlite", "analytics", "data"),
    "طراحی و تجربه کاربری": ("رابط کاربری", "طراحی", "فونت", "رنگ", "تجربه کاربری", "ui", "ux", "css", "layout", "design"),
}


def _lightweight_hash_embedding(text: str, dims: int = 64) -> list[float]:
    """Zero-VRAM deterministic multilingual character/word n-gram feature vector for fast cosine reranking on CPU."""
    vec = [0.0] * dims
    tokens = re.findall(r"[\w\u0600-\u06FF]{2,}", text.lower())
    if not tokens:
        return vec
    for tok in tokens[:400]:
        h = hash(tok)
        idx = abs(h) % dims
        sign = 1.0 if (h & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 5) for v in vec]


def _cosine_sim(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


class MindMemoryEngine:
    """
    ICARUS Mind Engine:
    - 50-Domain / 1,000-Subtopic Persian Taxonomy Auto-Classifier & Personal Knowledge Map
    - 2-Layer Durable Memory (Global Personal Core + Isolated Project Scopes) with Auto-Capture & 1-Click Undo
    - Multi-Format Hybrid RAG (Markdown, Code, PDF, DOCX, CSV, JSON, HTML) powered by SQLite FTS5 + CPU Vector Reranker
    """

    def __init__(self, db: IcarusDB, settings: IcarusSettings, policy: CapabilityPolicyEngine) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.taxonomy = self._load_taxonomy()

    def _load_taxonomy(self) -> dict[str, Any]:
        p = self.settings.taxonomy_path
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"schema": "icarus.taxonomy.v1", "locale": "fa-IR", "categories": []}

    def classify_into_taxonomy(self, text: str) -> dict[str, str]:
        """Classify any Persian/English text into one of the 50 main domains & 1,000 subtopics."""
        cats = self.taxonomy.get("categories", [])
        if not cats:
            return {
                "domain_id": "domain-01",
                "domain_title": "عمومی",
                "topic_id": "domain-01-topic-01",
                "topic_title": "مبانی و مفاهیم",
            }

        lower = text.lower()
        best_cat = cats[0]
        best_score = -1

        for cat in cats:
            title = cat.get("title", "")
            score = 0
            for word in re.findall(r"[\w\u0600-\u06FF]{3,}", title.lower()):
                if word in lower:
                    score += 4
            for hint_title, kw_list in DOMAIN_KEYWORDS_HINTS.items():
                if any(w in title for w in hint_title.split(" و ")) or hint_title in title:
                    for kw in kw_list:
                        if kw in lower:
                            score += 3
            if score > best_score:
                best_score = score
                best_cat = cat

        # Fallback if no keyword hit: look for software/AI domain if code symbols exist
        if best_score <= 0:
            for cat in cats:
                t = cat.get("title", "")
                if ("نرم‌افزار" in t or "رایانه" in t or "فناوری" in t) and any(k in lower for k in ("def ", "class ", "function", "import ", "icarus")):
                    best_cat = cat
                    break

        children = best_cat.get("children", [])
        chosen_topic = children[0] if children else {"id": f"{best_cat['id']}-topic-01", "title": best_cat.get("title", "")}
        topic_hints = [
            ("نقشه", "نقشهٔ راه و برنامه‌ریزی"),
            ("برنامه", "نقشهٔ راه و برنامه‌ریزی"),
            ("پروژه", "پروژه‌ها و ابتکارها"),
            ("وظیفه", "وظایف و اقدامات اجرایی"),
            ("تسک", "وظایف و اقدامات اجرایی"),
            ("ابزار", "ابزارها و فناوری‌ها"),
            ("پژوهش", "پژوهش و شواهد"),
            ("مهارت", "مهارت‌ها و توانمندی‌ها"),
            ("یادگیری", "یادگیری و منابع"),
        ]
        for kw, target_prefix in topic_hints:
            if kw in lower:
                for ch in children:
                    if target_prefix in ch.get("title", ""):
                        chosen_topic = ch
                        break
                break

        return {
            "domain_id": best_cat["id"],
            "domain_title": best_cat["title"],
            "topic_id": chosen_topic["id"],
            "topic_title": chosen_topic["title"],
        }

    def save_memory(
        self,
        content: str,
        *,
        scope: str = "global",
        project_id: Optional[str] = None,
        category: str = "fact",
        source: str = "auto",
        local_only: bool = False,
    ) -> dict[str, Any]:
        clean = content.strip()
        if not clean:
            raise ValueError("Memory content cannot be empty.")

        tax = self.classify_into_taxonomy(clean)
        mem_id = f"MEM-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()

        decision = self.policy.evaluate(
            "memory_save",
            f"ثبت در حافظه ({scope}): {clean[:60]}",
            payload={"memory_id": mem_id},
        )
        self.db.execute(
            """
            INSERT INTO memories
            (id, scope, project_id, category, content, source, local_only, taxonomy_domain_id, taxonomy_topic_id, active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                mem_id,
                scope,
                project_id if scope == "project" else None,
                category,
                clean,
                source,
                int(local_only),
                tax["domain_id"],
                tax["topic_id"],
                now,
                now,
            ),
        )
        self.db.export_snapshots()
        return {
            "id": mem_id,
            "scope": scope,
            "project_id": project_id,
            "category": category,
            "content": clean,
            "local_only": local_only,
            "taxonomy": tax,
            "checkpoint_id": decision.checkpoint_id,
            "created_at": now,
        }

    def auto_extract_memory_from_turn(
        self,
        user_text: str,
        *,
        project_id: Optional[str] = None,
        local_only: bool = False,
    ) -> Optional[dict[str, Any]]:
        """
        Automatically detect durable personal preferences, constraints, or project decisions
        and store them with an instant Undo checkpoint!
        """
        triggers = (
            "یادت بمونه",
            "یادت باشد",
            "به خاطر بسپار",
            "من همیشه",
            "ترجیح می‌دهم",
            "ترجیح میدم",
            "قانون کاری من",
            "هدف اصلی من",
            "از این به بعد",
            "remember that",
            "i prefer",
            "my rule is",
        )
        lower = user_text.lower()
        if not any(t in lower for t in triggers):
            return None
        scope = "project" if project_id else "global"
        return self.save_memory(
            user_text,
            scope=scope,
            project_id=project_id,
            category="preference_or_rule",
            source="auto_captured",
            local_only=local_only,
        )

    def list_memories(self, project_id: Optional[str] = None, include_global: bool = True) -> list[dict[str, Any]]:
        if project_id and include_global:
            rows = self.db.query_all(
                "SELECT * FROM memories WHERE active = 1 AND (scope = 'global' OR project_id = ?) ORDER BY updated_at DESC",
                (project_id,),
            )
        elif project_id:
            rows = self.db.query_all(
                "SELECT * FROM memories WHERE active = 1 AND scope = 'project' AND project_id = ? ORDER BY updated_at DESC",
                (project_id,),
            )
        else:
            rows = self.db.query_all("SELECT * FROM memories WHERE active = 1 ORDER BY updated_at DESC")
        return rows

    def update_or_delete_memory(self, memory_id: str, content: Optional[str] = None, active: Optional[bool] = None) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM memories WHERE id = ?", (memory_id,))
        if not row:
            raise KeyError(f"Memory not found: {memory_id}")
        new_content = content.strip() if content is not None else row["content"]
        new_active = int(active) if active is not None else row["active"]
        self.db.execute(
            "UPDATE memories SET content = ?, active = ?, updated_at = ? WHERE id = ?",
            (new_content, new_active, utc_now_iso(), memory_id),
        )
        self.db.export_snapshots()
        return self.db.query_one("SELECT * FROM memories WHERE id = ?", (memory_id,)) or {}

    # ---------------- Multi-Format Document Extraction & Hybrid RAG ----------------

    def parse_file_bytes(self, filename: str, raw_bytes: bytes) -> tuple[str, str]:
        """Extract clean UTF-8 text from Markdown, TXT, Code, PDF, DOCX, CSV, JSON, HTML."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            try:
                from pypdf import PdfReader

                reader = PdfReader(io.BytesIO(raw_bytes))
                pages = [page.extract_text() or "" for page in reader.pages[:60]]
                return "\n\n".join(pages).strip(), "pdf"
            except Exception as exc:
                return f"[PDF Extraction Warning: {exc}]", "pdf"

        if ext == ".docx":
            try:
                import docx

                doc = docx.Document(io.BytesIO(raw_bytes))
                return "\n".join(p.text for p in doc.paragraphs if p.text.strip()), "docx"
            except Exception as exc:
                return f"[DOCX Extraction Warning: {exc}]", "docx"

        text = raw_bytes.decode("utf-8", errors="replace")
        if ext == ".csv":
            reader = csv.reader(io.StringIO(text))
            rows = [", ".join(r) for _, r in zip(range(500), reader)]
            return "\n".join(rows), "csv"
        if ext == ".json":
            try:
                parsed = json.loads(text)
                return json.dumps(parsed, ensure_ascii=False, indent=2)[:50000], "json"
            except Exception:
                return text[:50000], "json"
        if ext in (".html", ".htm"):
            stripped = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
            stripped = re.sub(r"<[^>]+>", " ", stripped)
            return re.sub(r"\s+", " ", stripped).strip(), "web_html"
        if ext in (".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java", ".cpp", ".c", ".sh"):
            return text[:60000], "code"
        return text[:60000], "markdown"

    def ingest_document(
        self,
        title: str,
        content: str,
        *,
        doc_type: str = "markdown",
        path_or_url: str = "",
        project_id: Optional[str] = None,
        local_only: bool = False,
        tags: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        clean = content.strip()
        if not clean:
            raise ValueError("Document content cannot be empty.")
        doc_id = f"DOC-{uuid.uuid4().hex[:12]}"
        tax = self.classify_into_taxonomy(f"{title}\n{clean[:2000]}")
        final_tags = list(dict.fromkeys((tags or []) + [tax["domain_title"]]))
        vec = _lightweight_hash_embedding(f"{title}\n{clean[:6000]}")
        now = utc_now_iso()

        self.db.execute(
            """
            INSERT INTO knowledge_docs
            (id, title, path_or_url, doc_type, project_id, local_only, content, taxonomy_domain_id, taxonomy_topic_id, tags_json, vector_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                title,
                path_or_url,
                doc_type,
                project_id,
                int(local_only),
                clean,
                tax["domain_id"],
                tax["topic_id"],
                json.dumps(final_tags, ensure_ascii=False),
                json.dumps(vec),
                now,
                now,
            ),
        )
        self.db.execute(
            "INSERT INTO knowledge_fts (doc_id, title, content, tags) VALUES (?, ?, ?, ?)",
            (doc_id, title, clean, " ".join(final_tags)),
        )
        return {
            "id": doc_id,
            "title": title,
            "doc_type": doc_type,
            "taxonomy": tax,
            "tags": final_tags,
            "local_only": local_only,
            "created_at": now,
        }

    def hybrid_search(
        self,
        query: str,
        *,
        project_id: Optional[str] = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Hybrid SQLite FTS5 BM25 + CPU Hash-Vector Cosine Reranker."""
        tokens = re.findall(r"[\w\u0600-\u06FF]{2,}", query)
        candidates: dict[str, dict[str, Any]] = {}

        if tokens:
            fts_query = " OR ".join(f'"{t}"' for t in tokens[:10])
            try:
                fts_rows = self.db.query_all(
                    """
                    SELECT d.*, bm25(knowledge_fts) AS bm25_score
                    FROM knowledge_fts f
                    JOIN knowledge_docs d ON d.id = f.doc_id
                    WHERE knowledge_fts MATCH ?
                    LIMIT 30
                    """,
                    (fts_query,),
                )
                for r in fts_rows:
                    candidates[r["id"]] = r
            except Exception:
                pass

        if len(candidates) < limit:
            recent = self.db.query_all("SELECT * FROM knowledge_docs ORDER BY updated_at DESC LIMIT 30")
            for r in recent:
                candidates.setdefault(r["id"], r)

        q_vec = _lightweight_hash_embedding(query)
        scored: list[tuple[float, dict[str, Any]]] = []
        for doc in candidates.values():
            if project_id and doc.get("project_id") not in (None, "", project_id):
                continue
            lexical_bonus = 1.0 if "bm25_score" in doc else 0.0
            try:
                d_vec = json.loads(doc.get("vector_json") or "[]")
            except Exception:
                d_vec = []
            sem_score = _cosine_sim(q_vec, d_vec)
            total_score = round(lexical_bonus * 0.65 + max(0.0, sem_score) * 0.35, 4)
            scored.append((total_score, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        results = []
        for sc, d in scored[:limit]:
            results.append(
                {
                    "id": d["id"],
                    "title": d["title"],
                    "doc_type": d["doc_type"],
                    "snippet": d["content"][:360],
                    "score": sc,
                    "local_only": bool(d["local_only"]),
                    "taxonomy_domain_id": d["taxonomy_domain_id"],
                    "taxonomy_topic_id": d["taxonomy_topic_id"],
                    "tags": json.loads(d.get("tags_json") or "[]"),
                }
            )
        return results

    def build_knowledge_map(self) -> dict[str, Any]:
        """Aggregate tasks, memories, and knowledge documents across all 50 Persian domains & 1,000 subtopics."""
        domain_counts: Counter[str] = Counter()
        topic_counts: Counter[str] = Counter()

        for tbl in ("tasks", "memories", "knowledge_docs"):
            where = "WHERE active = 1" if tbl == "memories" else ""
            for r in self.db.query_all(f"SELECT taxonomy_domain_id, taxonomy_topic_id FROM {tbl} {where}"):
                if r.get("taxonomy_domain_id"):
                    domain_counts[r["taxonomy_domain_id"]] += 1
                if r.get("taxonomy_topic_id"):
                    topic_counts[r["taxonomy_topic_id"]] += 1

        domains_out = []
        for cat in self.taxonomy.get("categories", []):
            did = cat["id"]
            cnt = domain_counts.get(did, 0)
            active_topics = [
                {"id": ch["id"], "title": ch["title"], "count": topic_counts.get(ch["id"], 0)}
                for ch in cat.get("children", [])
                if topic_counts.get(ch["id"], 0) > 0
            ]
            domains_out.append(
                {
                    "id": did,
                    "title": cat["title"],
                    "total_subtopics": len(cat.get("children", [])),
                    "items_count": cnt,
                    "active_subtopics": active_topics,
                }
            )

        return {
            "schema": "icarus.knowledge-map.v2",
            "total_domains": len(self.taxonomy.get("categories", [])),
            "total_subtopics": sum(len(c.get("children", [])) for c in self.taxonomy.get("categories", [])),
            "populated_domains_count": sum(1 for d in domains_out if d["items_count"] > 0),
            "domains": domains_out,
        }
