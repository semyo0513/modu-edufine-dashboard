# -*- coding: utf-8 -*-
"""모두의 대시보드 - 스마트 PDF 툴킷 엔진 (pdf_toolkit_engine.py)
PyMuPDF(fitz) 및 pypdf 기반의 고성능 PDF 병합, 분할, 회전, 이미지 변환, 보안 관리
"""
import os
import sys
from typing import List, Dict, Any, Optional

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

try:
    import pypdf
except ImportError:
    pypdf = None


class PdfToolkitEngine:
    """PDF 종합 처리 엔진"""

    @staticmethod
    def parse_page_range(range_str: str, total_pages: int) -> List[int]:
        """
        페이지 범위 문자열(예: '1-3, 5, 7-10')을 0-based 인덱스 리스트로 파싱
        """
        pages = set()
        if not range_str or not range_str.strip():
            return list(range(total_pages))

        parts = [p.strip() for p in range_str.split(",") if p.strip()]
        for part in parts:
            if "-" in part:
                tokens = part.split("-")
                try:
                    start = int(tokens[0].strip())
                    end = int(tokens[1].strip())
                    for p in range(start, end + 1):
                        if 1 <= p <= total_pages:
                            pages.add(p - 1)
                except ValueError:
                    continue
            else:
                try:
                    p = int(part)
                    if 1 <= p <= total_pages:
                        pages.add(p - 1)
                except ValueError:
                    continue
        return sorted(list(pages))

    @classmethod
    def get_pdf_info(cls, file_path: str) -> Dict[str, Any]:
        """PDF 파일의 페이지 수, 암호화 여부, 메타데이터 확인"""
        if not os.path.exists(file_path):
            return {"error": "파일을 찾을 수 없습니다."}

        info = {
            "file_name": os.path.basename(file_path),
            "file_size_kb": round(os.path.getsize(file_path) / 1024, 1),
            "page_count": 0,
            "is_encrypted": False,
            "title": "",
            "author": "",
        }

        if fitz:
            try:
                doc = fitz.open(file_path)
                info["page_count"] = len(doc)
                info["is_encrypted"] = doc.is_encrypted
                meta = doc.metadata or {}
                info["title"] = meta.get("title", "")
                info["author"] = meta.get("author", "")
                doc.close()
                return info
            except Exception as e:
                pass

        if pypdf:
            try:
                reader = pypdf.PdfReader(file_path)
                info["is_encrypted"] = reader.is_encrypted
                info["page_count"] = len(reader.pages)
                meta = reader.metadata
                if meta:
                    info["title"] = str(meta.title or "")
                    info["author"] = str(meta.author or "")
                return info
            except Exception as e:
                return {"error": str(e)}

        return {"error": "PDF 라이브러리가 로드되지 않았습니다."}

    @classmethod
    def merge_pdfs(cls, file_paths: List[str], output_path: str) -> bool:
        """여러 PDF 파일을 하나로 결합"""
        if not file_paths:
            return False

        if fitz:
            doc_out = fitz.open()
            try:
                for fp in file_paths:
                    if os.path.exists(fp):
                        sub_doc = fitz.open(fp)
                        doc_out.insert_pdf(sub_doc)
                        sub_doc.close()
                doc_out.save(output_path)
                doc_out.close()
                return True
            except Exception as e:
                if doc_out:
                    doc_out.close()
                # fallback to pypdf
                pass

        if pypdf:
            merger = pypdf.PdfMerger()
            try:
                for fp in file_paths:
                    merger.append(fp)
                merger.write(output_path)
                merger.close()
                return True
            except Exception:
                return False

        return False

    @classmethod
    def split_pdf_to_pages(cls, file_path: str, output_dir: str, prefix: str = "page") -> List[str]:
        """PDF를 1페이지씩 개별 파일로 분할"""
        os.makedirs(output_dir, exist_ok=True)
        created_files = []

        if fitz:
            doc = fitz.open(file_path)
            base_stem = os.path.splitext(os.path.basename(file_path))[0]
            try:
                for i in range(len(doc)):
                    new_doc = fitz.open()
                    new_doc.insert_pdf(doc, from_page=i, to_page=i)
                    out_name = f"{base_stem}_{prefix}_{i+1:03d}.pdf"
                    out_path = os.path.join(output_dir, out_name)
                    new_doc.save(out_path)
                    new_doc.close()
                    created_files.append(out_path)
                doc.close()
                return created_files
            except Exception:
                doc.close()

        if pypdf:
            reader = pypdf.PdfReader(file_path)
            base_stem = os.path.splitext(os.path.basename(file_path))[0]
            for i, page in enumerate(reader.pages):
                writer = pypdf.PdfWriter()
                writer.add_page(page)
                out_name = f"{base_stem}_{prefix}_{i+1:03d}.pdf"
                out_path = os.path.join(output_dir, out_name)
                with open(out_path, "wb") as f:
                    writer.write(f)
                created_files.append(out_path)
            return created_files

        return created_files

    @classmethod
    def extract_pages(cls, file_path: str, range_str: str, output_path: str) -> bool:
        """지정한 페이지 범위만 추출하여 새 PDF로 저장"""
        if fitz:
            doc = fitz.open(file_path)
            total = len(doc)
            selected_indices = cls.parse_page_range(range_str, total)
            if not selected_indices:
                doc.close()
                return False

            new_doc = fitz.open()
            try:
                for idx in selected_indices:
                    new_doc.insert_pdf(doc, from_page=idx, to_page=idx)
                new_doc.save(output_path)
                new_doc.close()
                doc.close()
                return True
            except Exception:
                doc.close()
                return False

        if pypdf:
            reader = pypdf.PdfReader(file_path)
            total = len(reader.pages)
            selected_indices = cls.parse_page_range(range_str, total)
            if not selected_indices:
                return False

            writer = pypdf.PdfWriter()
            for idx in selected_indices:
                writer.add_page(reader.pages[idx])
            with open(output_path, "wb") as f:
                writer.write(f)
            return True

        return False

    @classmethod
    def rotate_pdf(cls, file_path: str, angle: int, range_str: str, output_path: str) -> bool:
        """지정 페이지를 시계 방향(90, 180, 270도)으로 회전"""
        if fitz:
            doc = fitz.open(file_path)
            total = len(doc)
            indices = cls.parse_page_range(range_str, total)
            try:
                for idx in indices:
                    page = doc[idx]
                    page.set_rotation((page.rotation + angle) % 360)
                doc.save(output_path)
                doc.close()
                return True
            except Exception:
                doc.close()
                return False

        if pypdf:
            reader = pypdf.PdfReader(file_path)
            writer = pypdf.PdfWriter()
            total = len(reader.pages)
            indices = set(cls.parse_page_range(range_str, total))

            for i, page in enumerate(reader.pages):
                if i in indices:
                    page.rotate(angle)
                writer.add_page(page)

            with open(output_path, "wb") as f:
                writer.write(f)
            return True

        return False

    @classmethod
    def pdf_to_images(
        cls,
        file_path: str,
        output_dir: str,
        dpi: int = 200,
        fmt: str = "png",
        range_str: str = ""
    ) -> List[str]:
        """PDF를 고해상도 이미지(PNG/JPG)로 일괄 렌더링 변환"""
        if not fitz:
            return []

        os.makedirs(output_dir, exist_ok=True)
        doc = fitz.open(file_path)
        total = len(doc)
        indices = cls.parse_page_range(range_str, total)
        base_stem = os.path.splitext(os.path.basename(file_path))[0]
        result_paths = []

        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)

        for idx in indices:
            page = doc[idx]
            pix = page.get_pixmap(matrix=mat, alpha=False)
            ext = fmt.lower()
            out_name = f"{base_stem}_p{idx+1:03d}.{ext}"
            out_p = os.path.join(output_dir, out_name)
            pix.save(out_p)
            result_paths.append(out_p)

        doc.close()
        return result_paths

    @classmethod
    def protect_pdf(cls, file_path: str, password: str, output_path: str) -> bool:
        """PDF에 열기 비밀번호 암호화 설정"""
        if pypdf:
            reader = pypdf.PdfReader(file_path)
            writer = pypdf.PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            writer.encrypt(user_password=password, owner_password=password)
            with open(output_path, "wb") as f:
                writer.write(f)
            return True

        if fitz:
            doc = fitz.open(file_path)
            doc.save(
                output_path,
                encryption=fitz.PDF_ENCRYPT_AES_256,
                user_pw=password,
                owner_pw=password,
            )
            doc.close()
            return True

        return False

    @classmethod
    def unlock_pdf(cls, file_path: str, password: str, output_path: str) -> bool:
        """비밀번호로 잠긴 PDF의 암호를 해제하여 저장"""
        if fitz:
            doc = fitz.open(file_path)
            if doc.is_encrypted:
                rc = doc.authenticate(password)
                if rc <= 0:
                    doc.close()
                    return False
            doc.save(output_path, encryption=fitz.PDF_ENCRYPT_KEEP)
            doc.close()
            return True

        if pypdf:
            reader = pypdf.PdfReader(file_path)
            if reader.is_encrypted:
                reader.decrypt(password)
            writer = pypdf.PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            with open(output_path, "wb") as f:
                writer.write(f)
            return True

        return False

    @classmethod
    def extract_text(cls, file_path: str, max_pages: int = 10) -> str:
        """PDF 문서의 텍스트 추출"""
        if fitz:
            doc = fitz.open(file_path)
            text_parts = []
            for i, page in enumerate(doc):
                if i >= max_pages:
                    text_parts.append(f"\n... (총 {len(doc)}페이지 중 {max_pages}페이지만 미리보기)")
                    break
                text_parts.append(f"--- [ {i+1} 페이지 ] ---\n" + page.get_text())
            doc.close()
            return "\n".join(text_parts)

        if pypdf:
            reader = pypdf.PdfReader(file_path)
            text_parts = []
            for i, page in enumerate(reader.pages):
                if i >= max_pages:
                    text_parts.append(f"\n... (총 {len(reader.pages)}페이지 중 {max_pages}페이지만 미리보기)")
                    break
                text_parts.append(f"--- [ {i+1} 페이지 ] ---\n" + (page.extract_text() or ""))
            return "\n".join(text_parts)

        return "텍스트를 추출할 수 없습니다."
