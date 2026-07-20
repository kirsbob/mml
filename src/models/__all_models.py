# Import all models to ensure they are registered with SQLAlchemy metadata
import src.models.user  # noqa: F401
import src.models.fund  # noqa: F401
import src.models.nav  # noqa: F401
import src.models.market  # noqa: F401
import src.models.holding  # noqa: F401
import src.models.news  # noqa: F401
import src.models.announcement  # noqa: F401
import src.models.analysis  # noqa: F401
import src.models.advice  # noqa: F401
import src.models.portfolio  # noqa: F401
import src.models.report  # noqa: F401
import src.models.risk  # noqa: F401
import src.models.log  # noqa: F401
import src.trading.models  # noqa: F401
