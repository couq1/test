"""Legacy spec names; new code imports ingestion/research.specifications explicitly."""

from absg_data.ingestion.specifications import SourceSpec as SourceDeclaration
from absg_data.ingestion.specifications import load_source_spec as load_source
from absg_data.research.specifications import SPLIT_RULES as SPLIT_RULES
from absg_data.research.specifications import ResearchSpec as Declaration
from absg_data.research.specifications import load_research_spec as load

__all__ = ["SPLIT_RULES", "Declaration", "SourceDeclaration", "load", "load_source"]
