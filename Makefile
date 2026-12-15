.PHONY: test test-python test-terraform audit-sample fmt

test: test-python test-terraform

test-python:
	python3 -m unittest discover -s tests -v

audit-sample:
	python3 -m plan_audit.audit samples/plan.json samples/policy.json || true

fmt:
	terraform fmt -recursive terraform

test-terraform:
	terraform -chdir=terraform/environments/dev init -backend=false -input=false
	terraform -chdir=terraform/environments/dev validate
	terraform -chdir=terraform/environments/dev test
