CREATE SCHEMA utility;
CREATE SCHEMA notification;
SET search_path TO utility;
CREATE TABLE issues (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	title VARCHAR(200) NOT NULL,
	description TEXT NOT NULL,
	address VARCHAR(255) NOT NULL,
	category VARCHAR(30) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (id)
);
CREATE INDEX ix_issues_category ON issues (category);
CREATE INDEX ix_issues_status ON issues (status);
CREATE INDEX ix_issues_user_id ON issues (user_id);
CREATE TABLE issue_status_history (
	id SERIAL NOT NULL,
	issue_id INTEGER NOT NULL,
	old_status VARCHAR(20),
	new_status VARCHAR(20) NOT NULL,
	changed_by INTEGER NOT NULL,
	comment TEXT,
	changed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(issue_id) REFERENCES issues (id) ON DELETE CASCADE
);
CREATE INDEX ix_issue_status_history_issue_id ON issue_status_history (issue_id);

CREATE TABLE notification.notifications (
    id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL, title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL, source VARCHAR(100), is_read BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_notification_user ON notification.notifications(user_id);
WITH demo AS (
    INSERT INTO utility.issues(user_id,title,description,address,category,status)
    VALUES (1,'Учебная заявка','Проверка освещения','ул. Ленина, 1','electricity','new')
    RETURNING id
)
INSERT INTO utility.issue_status_history(issue_id,new_status,changed_by)
SELECT id,'new',1 FROM demo;
