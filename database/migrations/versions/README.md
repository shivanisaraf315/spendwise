# Schema revisions

Keep reviewed Alembic revisions here. Register new tables with the shared metadata in backend/app/infrastructure/database.py before autogeneration. Review migrations against an isolated PostgreSQL database before release. Revision 0001_identity adds verified users and profiles. It deliberately refuses destructive downgrade. Plan restoration from a verified backup before production changes.
