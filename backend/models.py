"""PostgreSQL records. Time columns refer to distinct events, always UTC."""

from datetime import UTC, datetime

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, declared_attr
from sqlalchemy.orm import mapped_column as col


def now():
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


def fk(table, **kw):
    return col(sa.ForeignKey(table + ".id"), nullable=False, index=True, **kw)


def string(length=128, **kw):
    return col(sa.String(length), nullable=False, **kw)


def money():
    return col(sa.Numeric(28, 10), nullable=False)


def stamp(**kw):
    return col(sa.DateTime(timezone=True), nullable=False, **kw)


class Record(Base):
    __abstract__ = True
    id = col(sa.Integer, primary_key=True)
    source = string()
    observed_at = stamp(index=True)
    published_at = stamp()
    available_at = stamp(index=True)
    ingested_at = stamp(default=now, server_default=sa.func.now())


class User(Record):
    __tablename__ = "users"
    email = string(320, unique=True)
    password_hash = string(256)


class LoginSession(Record):
    __tablename__ = "sessions"
    owner_id = fk("users")
    digest = string(64, unique=True)
    expires_at = stamp(index=True)


class Exchange(Record):
    __tablename__ = "exchanges"
    code = string(32, unique=True)
    timezone = string(64)
    name = string()


class Asset(Record):
    __tablename__ = "assets"
    symbol = string(64, index=True)
    exchange_id = fk("exchanges")
    name = string(256)
    currency = string(8)
    kind = string(32)
    __table_args__ = (sa.UniqueConstraint("exchange_id", "symbol"),)


class Provider(Record):
    __tablename__ = "data_providers"
    name = string(unique=True)
    mode = string(32)
    requires_key = col(sa.Boolean, nullable=False)


class Bar(Record):
    __abstract__ = True
    asset_id = fk("assets")
    open = money()
    high = money()
    low = money()
    close = money()
    volume = col(sa.Numeric(30, 6))
    adjusted_close = col(sa.Numeric(28, 10))
    timeframe = string(10)

    @declared_attr.directive
    def __table_args__(cls):
        return (
            sa.UniqueConstraint(
                "asset_id", "timeframe", "source", "observed_at", "available_at"
            ),
            sa.CheckConstraint(
                "high >= greatest(open,close) AND low <= least(open,close) AND low > 0 AND (volume IS NULL OR volume >= 0)"
            ),
            sa.CheckConstraint(
                "observed_at <= published_at AND published_at <= available_at"
            ),
        )


class HistoricalPrice(Bar):
    __tablename__ = "historical_prices"


class IntradayCandle(Bar):
    __tablename__ = "intraday_candles"


class CorporateAction(Record):
    __tablename__ = "corporate_actions"
    asset_id = fk("assets")
    kind = string(32)
    effective_at = stamp()
    amount = money()
    __table_args__ = (
        sa.UniqueConstraint(
            "asset_id", "source", "kind", "effective_at", "available_at"
        ),
    )


class TechnicalIndicator(Record):
    __tablename__ = "technical_indicators"
    asset_id = fk("assets")
    timeframe = string(10)
    name = string()
    value = col(sa.Float, nullable=False)
    __table_args__ = (
        sa.UniqueConstraint(
            "asset_id", "timeframe", "name", "source", "observed_at", "available_at"
        ),
    )


class Fundamental(Record):
    __tablename__ = "fundamental_data"
    asset_id = fk("assets")
    period_end = col(sa.Date, nullable=False)
    metric = string()
    value = money()
    unit = string(32)


class EconomicIndicator(Record):
    __tablename__ = "economic_indicators"
    country = string(8)
    series = string()
    value = money()
    unit = string(32)


class Article(Record):
    __tablename__ = "news_articles"
    # Indexing time can be known even when the publisher time is unavailable.
    published_at = col(sa.DateTime(timezone=True), nullable=True)
    title = string(512)
    url = string(2048)
    summary = col(sa.Text)
    fingerprint = col(sa.String(64), unique=True)
    intelligence = col(JSONB)
    cluster_id = col(sa.Integer, index=True)
    excerpt = col(sa.Text)
    asset_id = col(sa.ForeignKey("assets.id"), index=True)


class Sentiment(Record):
    __tablename__ = "sentiment_scores"
    article_id = fk("news_articles")
    score = col(sa.Float, nullable=False)
    method = string()
    __table_args__ = (sa.CheckConstraint("score BETWEEN -1 AND 1"),)


class Event(Record):
    __tablename__ = "geopolitical_events"
    region = string()
    description = col(sa.Text, nullable=False)
    severity = string(16)


class InstitutionalActivity(Record):
    __tablename__ = "institutional_activity"
    exchange_id = fk("exchanges")
    institution = string()
    net_value = money()
    currency = string(8)


class ModelVersion(Record):
    __tablename__ = "model_versions"
    name = string()
    version = string()
    trained_until = stamp()
    metrics = col(JSONB, nullable=False)
    __table_args__ = (sa.UniqueConstraint("name", "version"),)


class Prediction(Record):
    __tablename__ = "predictions"
    model_id = fk("model_versions")
    asset_id = fk("assets")
    horizon = string(32)
    target_at = stamp()
    forecast = money()


class Outcome(Record):
    __tablename__ = "prediction_outcomes"
    prediction_id = fk("predictions")
    realized = money()


class Owned(Record):
    __abstract__ = True
    owner_id = fk("users")


class Backtest(Owned):
    __tablename__ = "backtest_results"
    asset_id = fk("assets")
    strategy = string()
    start_at = stamp()
    end_at = stamp()
    metrics = col(JSONB, nullable=False)


class Watchlist(Owned):
    __tablename__ = "watchlists"
    name = string()
    asset_id = fk("assets")
    __table_args__ = (sa.UniqueConstraint("owner_id", "name", "asset_id"),)


class Portfolio(Owned):
    __tablename__ = "portfolios"
    name = string()
    currency = string(8)
    cash = money()
    __table_args__ = (
        sa.UniqueConstraint("owner_id", "name"),
        sa.CheckConstraint("cash >= 0"),
    )


class PaperTrade(Owned):
    __tablename__ = "paper_trades"
    portfolio_id = fk("portfolios")
    asset_id = fk("assets")
    side = string(4)
    quantity = col(sa.Integer, nullable=False)
    price = money()
    __table_args__ = (
        sa.CheckConstraint("quantity > 0 AND price > 0 AND side IN ('buy','sell')"),
    )


class Alert(Owned):
    __tablename__ = "alerts"
    asset_id = fk("assets")
    direction = string(8)
    threshold = money()
    enabled = col(sa.Boolean, nullable=False)


class Audit(Owned):
    __tablename__ = "audit_logs"
    action = string()
    entity = string()
    record_id = col(sa.Integer, nullable=False)


def local(source="workspace"):
    instant = now()
    return {
        "source": source,
        "observed_at": instant,
        "published_at": instant,
        "available_at": instant,
        "ingested_at": instant,
    }


class GlobalObservation(Record):
    """One vintage of a scalar reading or an announced release schedule."""

    __tablename__ = "global_observations"
    series = string(40)
    unit = string(32)
    value = col(sa.Numeric(28, 10))
    scheduled_for = col(sa.DateTime(timezone=True))
    timing = string(24)
    __table_args__ = (
        sa.UniqueConstraint("series", "source", "observed_at", "available_at"),
        sa.CheckConstraint("published_at <= available_at"),
        sa.CheckConstraint("(value IS NULL) <> (scheduled_for IS NULL)"),
    )


class GeoSignal(Base):
    __tablename__ = "geo_signals"
    event_id = col(sa.ForeignKey("geopolitical_events.id"), primary_key=True)
    article_id = col(sa.ForeignKey("news_articles.id"), unique=True)
    fingerprint = string(64, unique=True)
    episode = string(128, index=True)
    category = string(64, index=True)
    evidence = col(JSONB, nullable=False)
    embedding = col(Vector(384), nullable=False)


class MetalObservation(Record):
    __tablename__ = "metal_observations"
    series = string(40, index=True)
    instrument = string(128, default="")
    expiry = col(sa.Date)
    unit = string(32)
    value = money()
    timing = string(24)
    __table_args__ = (
        sa.UniqueConstraint(
            "series",
            "instrument",
            "expiry",
            "source",
            "observed_at",
            "available_at",
            postgresql_nulls_not_distinct=True,
            name="uq_metal_vintage",
        ),
        sa.CheckConstraint(
            "observed_at <= published_at AND published_at <= available_at"
        ),
    )


class Disclosure(Record):
    """Complete revision of one report, ownership return or issuer update."""

    __tablename__ = "equity_disclosures"
    asset_id = fk("assets")
    company = string(256)
    sector = string()
    industry_type = string(16)
    scope = string(16)
    period_end = col(sa.Date, nullable=False)
    report = string(20)
    url = string(2048)
    facts = col(JSONB, nullable=False)
    __table_args__ = (
        sa.UniqueConstraint(
            "asset_id",
            "scope",
            "period_end",
            "report",
            "available_at",
            name="uq_equity_release",
        ),
        sa.CheckConstraint(
            "observed_at <= published_at AND published_at <= available_at"
        ),
    )


class PaperBook(Record):
    """One transactionally locked virtual ledger per user."""

    __tablename__ = "paper_books"
    owner_id = col(sa.ForeignKey("users.id"), unique=True, nullable=False)
    state = col(JSONB, nullable=False)
