"""Frozen Relay baseline schema from Git commit aed1d07.

Do not import live model metadata into historical Alembic migrations.
"""
from alembic import op

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    conn.exec_driver_sql('CREATE TABLE tenants (\n\tid VARCHAR(36) NOT NULL, \n\tname VARCHAR(120) NOT NULL, \n\tPRIMARY KEY (id)\n)')
    conn.exec_driver_sql('CREATE TABLE kb_documents (\n\tid VARCHAR(36) NOT NULL, \n\ttenant_id VARCHAR(36) NOT NULL, \n\tfilename VARCHAR(255) NOT NULL, \n\ttitle VARCHAR(255) NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\terror TEXT, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(tenant_id) REFERENCES tenants (id)\n)')
    conn.exec_driver_sql('CREATE INDEX ix_documents_tenant ON kb_documents (tenant_id)')
    conn.exec_driver_sql('CREATE TABLE tickets (\n\tid VARCHAR(36) NOT NULL, \n\ttenant_id VARCHAR(36) NOT NULL, \n\tsubject VARCHAR(255) NOT NULL, \n\tstatus VARCHAR(30) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(tenant_id) REFERENCES tenants (id)\n)')
    conn.exec_driver_sql('CREATE INDEX ix_tickets_tenant_created ON tickets (tenant_id, created_at)')
    conn.exec_driver_sql('CREATE TABLE users (\n\tid VARCHAR(36) NOT NULL, \n\ttenant_id VARCHAR(36) NOT NULL, \n\temail VARCHAR(255) NOT NULL, \n\tpassword_hash VARCHAR(255) NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (email), \n\tFOREIGN KEY(tenant_id) REFERENCES tenants (id)\n)')
    conn.exec_driver_sql('CREATE INDEX ix_users_tenant ON users (tenant_id)')
    conn.exec_driver_sql('CREATE TABLE kb_chunks (\n\tid VARCHAR(36) NOT NULL, \n\ttenant_id VARCHAR(36) NOT NULL, \n\tdocument_id VARCHAR(36) NOT NULL, \n\tposition INTEGER NOT NULL, \n\tcontent TEXT NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(tenant_id) REFERENCES tenants (id), \n\tFOREIGN KEY(document_id) REFERENCES kb_documents (id)\n)')
    conn.exec_driver_sql('CREATE INDEX ix_chunks_tenant_document ON kb_chunks (tenant_id, document_id)')
    conn.exec_driver_sql('CREATE TABLE ticket_messages (\n\tid VARCHAR(36) NOT NULL, \n\ttenant_id VARCHAR(36) NOT NULL, \n\tticket_id VARCHAR(36) NOT NULL, \n\tbody TEXT NOT NULL, \n\tis_customer BOOLEAN NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(tenant_id) REFERENCES tenants (id), \n\tFOREIGN KEY(ticket_id) REFERENCES tickets (id)\n)')
    conn.exec_driver_sql('CREATE INDEX ix_messages_tenant_ticket ON ticket_messages (tenant_id, ticket_id)')


def downgrade():
    op.drop_table('ticket_messages')
    op.drop_table('kb_chunks')
    op.drop_table('users')
    op.drop_table('tickets')
    op.drop_table('kb_documents')
    op.drop_table('tenants')
