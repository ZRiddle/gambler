docker-build-ingest:
	docker build -f docker/ingest.Dockerfile -t evf-ingest:latest .

docker-build-exec:
	docker build -f docker/execute.Dockerfile -t evf-exec:latest .

docker-up:
	docker run -d --name ingest evf-ingest:latest
	docker run -d --name exec evf-exec:latest