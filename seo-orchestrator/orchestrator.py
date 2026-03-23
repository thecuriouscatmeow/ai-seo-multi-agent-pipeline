#!/usr/bin/env python3
"""
SEO Intelligence Orchestrator — Entry Point
============================================
Three-stage pipeline: collect → validate → analyze.

Usage:
    python orchestrator.py collect              # Pipeline 1: Data Collection
    python orchestrator.py validate             # Pipeline 2: Data Validation
    python orchestrator.py analyze              # Pipeline 3: Full Analysis
    python orchestrator.py analyze --phase 10   # Single analysis phase
    python orchestrator.py full                 # All 3 pipelines sequentially
    python orchestrator.py --phase 5            # [Legacy] Run a specific phase (1-14)
    python orchestrator.py --dry-run            # [Legacy] Dry run full pipeline
    python orchestrator.py --query-budget 30
    python orchestrator.py --strategy-option strategic_growth
"""

import asyncio
import argparse
import logging
import yaml
from pathlib import Path

# ── Configuration ───────────────────────────────────────────────────────────

CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_config() -> dict:
    """Load and return the YAML configuration."""
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


# ── Logging ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("orchestrator")


# ── Phase Runners ───────────────────────────────────────────────────────────

async def run_phase_1(config: dict, dry_run: bool = False) -> None:
    """Phase 1: Crawling Layer."""
    from crawler.site_crawler import crawl_site
    from crawler.competitor_crawler import crawl_competitors

    logger.info("═══ Phase 1: Crawling Layer ═══")

    target_urls = config["site"]["target_urls"]
    brand_comps = config.get("brand_competitors", [])
    product_groups = config.get("product_competitors", [])
    total_product_comps = sum(len(pg.get("competitors", [])) for pg in product_groups)

    if dry_run:
        logger.info(f"[DRY RUN] Would crawl {len(target_urls)} site URLs")
        logger.info(f"[DRY RUN] Brand competitors: {[c['name'] for c in brand_comps]}")
        logger.info(f"[DRY RUN] Product competitor groups: {len(product_groups)} ({total_product_comps} total competitors)")
        return

    logger.info(f"Crawling {len(target_urls)} target URL(s)...")
    await crawl_site(target_urls, config)

    logger.info(f"Crawling competitors ({len(brand_comps)} brand, {total_product_comps} product)...")
    await crawl_competitors(config)

    logger.info("✅ Phase 1 complete. Outputs in .seo-memory/")



async def run_phase_2(config: dict, dry_run: bool = False) -> None:
    """Phase 2: Data Structuring Pipeline."""
    from structuring.normalizer import run_normalizer
    from structuring.validator import run_validator, print_seo_summary

    logger.info("═══ Phase 2: Data Structuring Pipeline ═══")

    if dry_run:
        logger.info("[DRY RUN] Would normalize audit_state.json → structured_pages.json")
        logger.info("[DRY RUN] Would validate all pages against CanonicalPage schema")
        return

    logger.info("Normalizing crawl data...")
    run_normalizer()

    logger.info("Validating schema...")
    passed = run_validator()
    print_seo_summary()

    if not passed:
        logger.error("❌ Phase 2 validation failed. Review errors above.")
        raise SystemExit(1)

    logger.info("✅ Phase 2 complete. Outputs in .seo-memory/structured_pages.json")



async def run_phase_3(config: dict, dry_run: bool = False) -> None:
    """Phase 3: Analysis Agent Layer — 2 Python agents (Entity + E-E-A-T handled by /seo-audit subagents)."""
    from agents.psychology_agent import PsychologyAgent
    from agents.funnel_agent import FunnelAgent

    logger.info("═══ Phase 3: Analysis Agent Layer ═══")

    agent_classes = [
        ("Psychology",   PsychologyAgent),
        ("Funnel",       FunnelAgent),
    ]

    if dry_run:
        for name, _ in agent_classes:
            logger.info(f"[DRY RUN] Would run {name} Agent")
        return

    for name, AgentClass in agent_classes:
        logger.info(f"Running {name} Agent...")
        agent = AgentClass(config)
        agent.run()

    logger.info("✅ Phase 3 complete. Outputs in .seo-memory/")


async def run_phase_4(config: dict, dry_run: bool = False) -> None:
    """Phase 4: Opportunity Detection."""
    from agents.opportunity_detector import OpportunityDetector

    logger.info("═══ Phase 4: Opportunity Detection ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Opportunity Detector")
        return

    detector = OpportunityDetector(config)
    detector.run()

    logger.info("✅ Phase 4 complete. Output: .seo-memory/content_opportunities.json")


async def run_phase_5(config: dict, dry_run: bool = False) -> None:
    """Phase 5: Synthesis Agent."""
    from agents.synthesis_agent import SynthesisAgent

    logger.info("═══ Phase 5: Synthesis Agent ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Synthesis Agent")
        return

    agent = SynthesisAgent(config)
    agent.run()

    logger.info("✅ Phase 5 complete. Output: .seo-memory/synthesis.json")


async def run_phase_6(config: dict, dry_run: bool = False) -> None:
    """Phase 6: Report Compiler."""
    from reporting.compiler import ReportCompiler

    logger.info("═══ Phase 6: Report Compiler ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Report Compiler")
        return

    compiler = ReportCompiler(config)
    compiler.run()

    logger.info("✅ Phase 6 complete. Reports generated in reports/")


async def run_phase_7(config: dict, dry_run: bool = False) -> bool:
    """Phase 7: QA Agent."""
    from agents.qa_agent import QAAgent

    logger.info("═══ Phase 7: QA Agent ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run QA Agent")
        return True

    agent = QAAgent(config)
    result = agent.run()

    if result.get("requires_rerun"):
        logger.warning("QA failed. Rerunning Synthesis (Phase 5)...")
        from agents.synthesis_agent import SynthesisAgent
        synth = SynthesisAgent(config)
        synth.run()
        
        # Re-verify once
        logger.info("Re-running QA Audit...")
        result = agent.run()

    if result.get("status") == "PASSED":
        logger.info("✅ Phase 7 complete. QA Passed.")
        return True
    else:
        logger.error("❌ Phase 7 failed. QA issues still present.")
        return False


async def run_phase_8(config: dict, dry_run: bool = False) -> None:
    """Phase 8: Competitor Discovery and Change Detection."""
    from agents.competitor_discovery import CompetitorDiscoveryAgent
    from agents.change_detector import CompetitorChangeDetector

    logger.info("═══ Phase 8: Competitor Discovery & Change Detection ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Competitor Discovery and Change Detection")
        return

    # 1. Discovery
    discovery_agent = CompetitorDiscoveryAgent(config)
    await discovery_agent.run()

    # 2. Change Detection
    change_detector = CompetitorChangeDetector(config)
    change_detector.run()

    logger.info("✅ Phase 8 complete. Monitoring complete.")


async def run_phase_9(config: dict, dry_run: bool = False) -> None:
    """Phase 9: Programmatic SEO Generator."""
    from generator.programmatic_generator import ProgrammaticGenerator

    logger.info("═══ Phase 9: Programmatic SEO Generator ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Programmatic Generator")
        return

    generator = ProgrammaticGenerator(config)
    generator.run()

    logger.info("✅ Phase 9 complete. Content generated in reports/opportunity_reports/")


# ── Phase 10–14: Strategy Intelligence Phases ──────────────────────────────

async def run_phase_10(config: dict, dry_run: bool = False) -> None:
    """Phase 10: Query Intelligence."""
    from agents.query_intelligence_agent import QueryIntelligenceAgent

    logger.info("═══ Phase 10: Query Intelligence ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Query Intelligence Agent")
        return

    agent = QueryIntelligenceAgent(config)
    agent.run()

    logger.info("✅ Phase 10 complete. Output: .seo-memory/query_map.json")


async def run_phase_11(config: dict, dry_run: bool = False) -> None:
    """Phase 11: Market Intelligence."""
    from agents.market_intelligence_agent import MarketIntelligenceAgent

    logger.info("═══ Phase 11: Market Intelligence ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Market Intelligence Agent")
        return

    agent = MarketIntelligenceAgent(config)
    agent.run()

    logger.info("✅ Phase 11 complete. Output: .seo-memory/market_intelligence.json")


async def run_phase_12(config: dict, dry_run: bool = False) -> None:
    """Phase 12: Strategy Engine."""
    from agents.strategy_engine import StrategyEngine

    logger.info("═══ Phase 12: Strategy Engine ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Strategy Engine")
        return

    agent = StrategyEngine(config)
    agent.run()

    logger.info("✅ Phase 12 complete. Output: .seo-memory/strategy.json")


async def run_phase_13(config: dict, dry_run: bool = False) -> None:
    """Phase 13: Executive Report Compiler."""
    from reporting.compiler_v2 import ExecutiveReportCompiler

    logger.info("═══ Phase 13: Executive Report Compiler ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Executive Report Compiler")
        return

    compiler = ExecutiveReportCompiler(config)
    compiler.run()

    logger.info("✅ Phase 13 complete. Reports in reports/executive/")


async def run_phase_14(config: dict, dry_run: bool = False) -> None:
    """Phase 14: Playbook Generator."""
    from agents.playbook_generator import PlaybookGenerator

    logger.info("═══ Phase 14: Playbook Generator ═══")

    if dry_run:
        logger.info("[DRY RUN] Would run Playbook Generator")
        return

    agent = PlaybookGenerator(config)
    agent.run()

    logger.info("✅ Phase 14 complete. Output: .seo-memory/execution_playbook.json")


# ── Phase Map (module-level for pipeline functions) ──────────────────────────

phases_map: dict = {
    1: run_phase_1,
    2: run_phase_2,
    3: run_phase_3,
    4: run_phase_4,
    5: run_phase_5,
    6: run_phase_6,
    7: run_phase_7,
    8: run_phase_8,
    9: run_phase_9,
    10: run_phase_10,
    11: run_phase_11,
    12: run_phase_12,
    13: run_phase_13,
    14: run_phase_14,
}


# ── Pipeline Functions ───────────────────────────────────────────────────────

async def run_collection_pipeline(config: dict, dry_run: bool = False) -> None:
    """Pipeline 1: Data Collection — crawl, discover, classify, merge, normalize."""
    logger.info("═══ Collection Pipeline ═══")
    # Phase 1: Crawl own site + competitors
    await run_phase_1(config, dry_run=dry_run)
    # Phase 2: Normalize
    await run_phase_2(config, dry_run=dry_run)
    # Phase 8: Discovery + change detection (now part of collection)
    await run_phase_8(config, dry_run=dry_run)
    logger.info("✅ Collection Pipeline complete.")


async def run_validation_pipeline(config: dict, dry_run: bool = False) -> None:
    """Pipeline 2: Data Validation — check data quality."""
    logger.info("═══ Validation Pipeline ═══")
    if dry_run:
        logger.info("[DRY RUN] Would run data quality validation")
        logger.info("✅ Validation Pipeline complete.")
        return
    try:
        from utils.data_quality import run_data_quality_checks
        report = run_data_quality_checks(config)
        status = "PASSED" if report.get("passed") else "FAILED"
        logger.info(f"Validation {status}. Report: .seo-memory/data_quality_report.json")
    except ImportError:
        logger.warning("data_quality module not yet available. Skipping validation.")
    logger.info("✅ Validation Pipeline complete.")


async def run_analysis_pipeline(
    config: dict,
    dry_run: bool = False,
    phase: int | None = None,
) -> None:
    """Pipeline 3: Analysis — run all analysis agents in order."""
    logger.info("═══ Analysis Pipeline ═══")

    # Analysis pipeline order: 3 → 4 → 5 → 10 → 11 → 12 → 13 → 14 → 6 → 7 → 9
    analysis_phases = [3, 4, 5, 10, 11, 12, 13, 14, 6, 7, 9]

    if phase is not None:
        if phase not in analysis_phases:
            logger.error(f"Phase {phase} is not an analysis phase. Valid: {analysis_phases}")
            return
        await phases_map[phase](config, dry_run=dry_run)
    else:
        # Run data_prep first
        if not dry_run:
            try:
                from utils.data_prep import prepare_analysis_data
                logger.info("Running data preparation...")
                prepare_analysis_data(config=config)
            except ImportError:
                logger.warning("data_prep module not yet available. Skipping data preparation.")
            except Exception as e:
                logger.error(f"Data prep failed: {e}")
                raise
        else:
            logger.info("[DRY RUN] Would run data preparation")

        # Build knowledge graph (after data_prep, before agents)
        if not dry_run:
            try:
                from utils.knowledge_graph import SEOKnowledgeGraph
                import json
                logger.info("Building knowledge graph...")
                memory_dir = Path(__file__).parent / config.get("output", {}).get("memory_dir", ".seo-memory")

                def _load_json_safe(path: Path):
                    if path.exists():
                        return json.loads(path.read_text(encoding="utf-8"))
                    return {}

                structured_data = _load_json_safe(memory_dir / "structured_pages.json")
                structured_pages = [
                    p for p in (structured_data.get("pages") or [])
                    if p.get("source") == "site"
                ]
                competitor_data = _load_json_safe(memory_dir / "competitor_cache.json")
                competitor_pages = competitor_data.get("pages") or []
                analysis_prep = _load_json_safe(memory_dir / "analysis_prep.json")
                query_map = _load_json_safe(memory_dir / "query_map.json") or None
                site_topology = _load_json_safe(memory_dir / "site_topology.json") or None

                kg = SEOKnowledgeGraph()
                kg.build_from_data(
                    structured_pages=structured_pages,
                    competitor_pages=competitor_pages,
                    analysis_prep=analysis_prep,
                    query_map=query_map,
                    site_topology=site_topology,
                )
                kg.save(memory_dir / "knowledge_graph.json")
                logger.info(
                    f"Knowledge graph built: {kg.graph.number_of_nodes()} nodes, "
                    f"{kg.graph.number_of_edges()} edges → .seo-memory/knowledge_graph.json"
                )
            except Exception as e:
                logger.warning(f"Knowledge graph build failed (non-fatal): {e}")
        else:
            logger.info("[DRY RUN] Would build knowledge graph")

        for ph in analysis_phases:
            await phases_map[ph](config, dry_run=dry_run)

    logger.info("✅ Analysis Pipeline complete.")


async def run_full_pipeline(config: dict, dry_run: bool = False) -> None:
    """Run all three pipelines sequentially: collect → validate → analyze."""
    logger.info("═══ Full Pipeline ═══")
    await run_collection_pipeline(config, dry_run=dry_run)
    await run_validation_pipeline(config, dry_run=dry_run)
    await run_analysis_pipeline(config, dry_run=dry_run)
    logger.info("✅ Full Pipeline complete.")


# ── Main (Legacy) ────────────────────────────────────────────────────────────

async def main(
    phase: int | None = None,
    dry_run: bool = False,
    query_budget: int | None = None,
    strategy_option: str | None = None,
) -> None:
    config = load_config()
    logger.info(f"SEO Orchestrator — Site: {config['site']['name']}")

    # Pass CLI overrides through config
    if query_budget is not None:
        config["_query_budget"] = query_budget
    if strategy_option is not None:
        config["_strategy_option"] = strategy_option

    phases = {
        1: run_phase_1,
        2: run_phase_2,
        3: run_phase_3,
        4: run_phase_4,
        5: run_phase_5,
        6: run_phase_6,
        7: run_phase_7,
        8: run_phase_8,
        9: run_phase_9,
        10: run_phase_10,
        11: run_phase_11,
        12: run_phase_12,
        13: run_phase_13,
        14: run_phase_14,
    }

    # Full pipeline ordering: analysis first, then strategy intelligence, then reporting
    full_pipeline_order = [1, 2, 3, 4, 5, 10, 11, 12, 13, 14, 6, 7, 8, 9]

    if phase is not None:
        if phase not in phases:
            logger.error(f"Phase {phase} is not yet implemented.")
            return
        await phases[phase](config, dry_run=dry_run)
    else:
        # Full pipeline — run in explicit order
        for ph in full_pipeline_order:
            await phases[ph](config, dry_run=dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SEO Intelligence Orchestrator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python orchestrator.py collect\n"
            "  python orchestrator.py validate\n"
            "  python orchestrator.py analyze\n"
            "  python orchestrator.py analyze --phase 10\n"
            "  python orchestrator.py full\n"
            "  python orchestrator.py --phase 5   (legacy)"
        ),
    )
    subparsers = parser.add_subparsers(dest="command")

    # collect subcommand
    collect_parser = subparsers.add_parser(
        "collect", help="Run collection pipeline (crawl + normalize + discover)"
    )
    collect_parser.add_argument("--dry-run", action="store_true", help="Print what would run without executing")

    # validate subcommand
    validate_parser = subparsers.add_parser(
        "validate", help="Run data validation pipeline"
    )
    validate_parser.add_argument("--dry-run", action="store_true", help="Print what would run without executing")

    # analyze subcommand
    analyze_parser = subparsers.add_parser(
        "analyze", help="Run analysis pipeline"
    )
    analyze_parser.add_argument("--phase", type=int, default=None, help="Run single analysis phase (3-9, 10-14)")
    analyze_parser.add_argument("--dry-run", action="store_true", help="Print what would run without executing")
    analyze_parser.add_argument("--query-budget", type=int, default=None, help="Override query budget for Phase 10")
    analyze_parser.add_argument("--strategy-option", type=str, default=None, help="Override strategy option for Phase 12")

    # full subcommand
    full_parser = subparsers.add_parser(
        "full", help="Run all pipelines sequentially (collect → validate → analyze)"
    )
    full_parser.add_argument("--dry-run", action="store_true", help="Print what would run without executing")
    full_parser.add_argument("--query-budget", type=int, default=None, help="Override query budget for Phase 10")
    full_parser.add_argument("--strategy-option", type=str, default=None, help="Override strategy option for Phase 12")

    # Legacy top-level flags (no subcommand)
    parser.add_argument("--phase", type=int, default=None, help="[Legacy] Run a specific phase only (1-14)")
    parser.add_argument("--dry-run", action="store_true", help="[Legacy] Print what would run without executing")
    parser.add_argument("--query-budget", type=int, default=None, help="Override query budget for Phase 10")
    parser.add_argument("--strategy-option", type=str, default=None, help="Override strategy option for Phase 12")

    args = parser.parse_args()

    # Route to appropriate pipeline
    if args.command == "collect":
        asyncio.run(run_collection_pipeline(load_config(), dry_run=args.dry_run))

    elif args.command == "validate":
        asyncio.run(run_validation_pipeline(load_config(), dry_run=args.dry_run))

    elif args.command == "analyze":
        config = load_config()
        if args.query_budget is not None:
            config["_query_budget"] = args.query_budget
        if args.strategy_option is not None:
            config["_strategy_option"] = args.strategy_option
        asyncio.run(run_analysis_pipeline(config, dry_run=args.dry_run, phase=args.phase))

    elif args.command == "full":
        config = load_config()
        if args.query_budget is not None:
            config["_query_budget"] = args.query_budget
        if args.strategy_option is not None:
            config["_strategy_option"] = args.strategy_option
        asyncio.run(run_full_pipeline(config, dry_run=args.dry_run))

    elif args.phase is not None:
        # Legacy compat: python orchestrator.py --phase N
        asyncio.run(main(
            phase=args.phase,
            dry_run=args.dry_run,
            query_budget=args.query_budget,
            strategy_option=args.strategy_option,
        ))

    else:
        # No subcommand, no --phase → show help
        parser.print_help()
