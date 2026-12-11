from __future__ import annotations

from .models import (
    CaseData,
    CategoryEvaluation,
    InvestigationReportRequest,
    ReasoningEvaluation,
    SessionState,
)


class ReasoningEvaluator:
    """Deterministic scoring for claims that can be objectively verified.

    Natural-language logical validity is intentionally left unscored until a
    separately validated evaluator is available.
    """

    VERIFIED_MAX = 70
    OVERALL_MAX = 100

    def evaluate(
        self,
        request: InvestigationReportRequest,
        session: SessionState,
        case: CaseData,
    ) -> ReasoningEvaluation:
        cited = set(request.evidence_ids)
        discovered = set(session.discovered_evidence)
        evidence_by_id = {item.id: item for item in case.evidence}
        suspect_by_id = {item.id: item for item in case.suspects}

        self._validate_request(
            request, discovered, evidence_by_id, suspect_by_id
        )

        evidence_score = sum(
            case.reasoning_rubric.evidence_points.get(evidence_id, 0)
            for evidence_id in cited
        )
        confirmed_evidence = [
            {
                "id": evidence_id,
                "title": evidence_by_id[evidence_id].title,
            }
            for evidence_id in request.evidence_ids
        ]
        confirmed_evidence_relations = [
            {
                "relation": item.relation,
                "source": evidence_by_id[item.source_evidence_id].title,
                "target": evidence_by_id[item.target_evidence_id].title,
                "description": item.description,
            }
            for item in case.reasoning_rubric.evidence_relations
            if {item.source_evidence_id, item.target_evidence_id}.issubset(cited)
        ]
        claim_assessments = [
            {
                "relation": item.relation,
                "evidence_id": item.evidence_id,
                "evidence": evidence_by_id[item.evidence_id].title,
                "description": item.description,
            }
            for item in case.reasoning_rubric.claim_evidence_relations
            if item.suspect_id == request.culprit_id and item.evidence_id in cited
        ]

        relation_by_pair = {
            (item.suspect_id, item.evidence_id): item
            for item in case.reasoning_rubric.contradiction_relations
        }
        matched_relations = []
        seen_relation_ids: set[str] = set()
        for link in request.contradiction_links:
            criterion = relation_by_pair.get((link.suspect_id, link.evidence_id))
            if criterion and criterion.id not in seen_relation_ids:
                matched_relations.append(criterion)
                seen_relation_ids.add(criterion.id)
        contradiction_score = sum(item.points for item in matched_relations)
        confirmed_contradictions = [
            {
                "suspect": suspect_by_id[item.suspect_id].name,
                "evidence": evidence_by_id[item.evidence_id].title,
                "feedback": item.feedback,
            }
            for item in matched_relations
        ]

        alternative_by_suspect = {
            item.suspect_id: item
            for item in case.reasoning_rubric.alternative_reviews
        }
        reviewed_alternatives = []
        alternative_findings = []
        for suspect_id in dict.fromkeys(request.alternative_suspect_ids):
            criterion = alternative_by_suspect.get(suspect_id)
            if criterion and cited.intersection(criterion.relevant_evidence_ids):
                reviewed_alternatives.append(criterion)
                alternative_findings.append(criterion.feedback)
        alternative_score = min(
            case.reasoning_rubric.alternative_max,
            sum(item.points for item in reviewed_alternatives),
        )

        contradiction_pairs = {
            (item.suspect_id, item.evidence_id)
            for item in case.reasoning_rubric.contradiction_relations
        }
        submitted_pairs = {
            (item.suspect_id, item.evidence_id)
            for item in request.contradiction_links
        }
        unsupported_claims = [
            "제출한 모순 연결 중 비공개 관계 기준으로 확인되지 않은 항목이 있습니다."
        ] if submitted_pairs - contradiction_pairs else []
        unsupported_claims.append(
            "서술형 논리의 타당성은 자동 채점하지 않았습니다. 사실 목록과 별도로 검토가 필요합니다."
        )

        reviewed_ids = {item.suspect_id for item in reviewed_alternatives}
        unreviewed_alternatives = [
            suspect.name
            for suspect in case.suspects
            if suspect.id != request.culprit_id and suspect.id not in reviewed_ids
        ]

        categories = {
            "evidence_identification": CategoryEvaluation(
                status="EVALUATED",
                score=evidence_score,
                max_score=25,
                findings=[
                    f"발견하고 인용한 검증 가능 증거 {len(confirmed_evidence)}개를 평가했습니다."
                ],
            ),
            "contradiction_detection": CategoryEvaluation(
                status="EVALUATED",
                score=contradiction_score,
                max_score=25,
                findings=[item.feedback for item in matched_relations],
                limitation="자유 서술의 의미가 아니라 제출한 용의자-증거 연결만 판정했습니다.",
            ),
            "logical_reasoning": CategoryEvaluation(
                status="NOT_EVALUATED",
                score=None,
                max_score=case.reasoning_rubric.logical_reasoning_max,
                findings=[
                    f"서술 {len(request.reasoning)}자와 인용 증거 {len(cited)}개를 저장했습니다."
                ],
                limitation="검증된 LLM 평가기 없이 자연어 논리의 타당성에 점수를 부여하지 않습니다.",
            ),
            "alternative_review": CategoryEvaluation(
                status="EVALUATED",
                score=alternative_score,
                max_score=case.reasoning_rubric.alternative_max,
                findings=alternative_findings,
                limitation="대안 가설을 관련 증거와 함께 검토했는지만 평가하며 서술의 타당성은 평가하지 않습니다.",
            ),
        }
        verified_score = evidence_score + contradiction_score + alternative_score
        next_steps = []
        if evidence_score < 25:
            next_steps.append("발견한 증거 중 결론을 지지하거나 반박하는 기록을 더 인용하세요.")
        if contradiction_score < 25:
            next_steps.append("용의자의 시간 진술과 객관적 출입·장치 기록을 직접 연결하세요.")
        if alternative_score < 20:
            next_steps.append("지목하지 않은 용의자도 관련 증거를 사용해 배제 가능한지 검토하세요.")
        next_steps.append("사실에서 결론으로 이어지는 각 추론 단계를 사람 또는 검증된 평가기로 검토하세요.")

        return ReasoningEvaluation(
            verified_score=verified_score,
            verified_max=self.VERIFIED_MAX,
            overall_score=None,
            overall_max=self.OVERALL_MAX,
            pending_points=case.reasoning_rubric.logical_reasoning_max,
            categories=categories,
            confirmed_evidence=confirmed_evidence,
            confirmed_evidence_relations=confirmed_evidence_relations,
            claim_assessments=claim_assessments,
            confirmed_contradictions=confirmed_contradictions,
            unsupported_claims=unsupported_claims,
            unreviewed_alternatives=unreviewed_alternatives,
            next_steps=next_steps,
            evaluator="python-rubric-v1",
            mode="deterministic",
        )

    @staticmethod
    def _validate_request(
        request: InvestigationReportRequest,
        discovered: set[str],
        evidence_by_id: dict,
        suspect_by_id: dict,
    ) -> None:
        if request.culprit_id not in suspect_by_id:
            raise ValueError("존재하지 않는 용의자입니다.")
        if len(request.evidence_ids) != len(set(request.evidence_ids)):
            raise ValueError("증거 ID를 중복 제출할 수 없습니다.")
        unknown = set(request.evidence_ids) - set(evidence_by_id)
        if unknown:
            raise ValueError("존재하지 않는 증거 ID가 포함되어 있습니다.")
        undiscovered = set(request.evidence_ids) - discovered
        if undiscovered:
            raise ValueError("발견하지 않은 증거는 보고서에 인용할 수 없습니다.")

        link_pairs = [(item.suspect_id, item.evidence_id) for item in request.contradiction_links]
        if len(link_pairs) != len(set(link_pairs)):
            raise ValueError("동일한 모순 연결을 중복 제출할 수 없습니다.")
        for link in request.contradiction_links:
            if link.suspect_id not in suspect_by_id:
                raise ValueError("모순 연결에 존재하지 않는 용의자가 포함되어 있습니다.")
            if link.evidence_id not in evidence_by_id:
                raise ValueError("모순 연결에 존재하지 않는 증거가 포함되어 있습니다.")
            if link.evidence_id not in discovered:
                raise ValueError("발견하지 않은 증거로 모순을 주장할 수 없습니다.")
            if link.evidence_id not in request.evidence_ids:
                raise ValueError("모순 연결의 증거는 근거 목록에도 포함해야 합니다.")

        if len(request.alternative_suspect_ids) != len(set(request.alternative_suspect_ids)):
            raise ValueError("대안 용의자를 중복 제출할 수 없습니다.")
        for suspect_id in request.alternative_suspect_ids:
            if suspect_id not in suspect_by_id:
                raise ValueError("존재하지 않는 대안 용의자입니다.")
            if suspect_id == request.culprit_id:
                raise ValueError("지목한 범인은 대안 용의자로 동시에 제출할 수 없습니다.")
