pipeline {
    agent any

    environment {
        COMPOSE_FILE = "../docker-compose.yml"
        DOCKERHUB_CREDENTIALS = credentials('dockerhub-credentials') // credenciales en Jenkins
        IMAGE_NAME = 'LucasGA94/kosmos-web'
        TAG = "latest"
    }

    stages {
        stage('Checkout') {
            steps {
                git branch: 'main', url: 'https://github.com/LucasGA94/kosmos.git'
            }
        }

        stage('Build Web') {
            steps {
                // Construir la imagen usando docker-compose
                sh "docker-compose -f ${COMPOSE_FILE} build web"
            }
        }

        stage('Tag Image') {
            steps {
                // Taggear la imagen para Docker Hub
                sh "docker tag kosmos-web:latest ${IMAGE_NAME}:${TAG}"
            }
        }

        stage('Login to Docker Hub') {
            steps {
                // Login seguro usando credenciales de Jenkins
                sh "echo ${DOCKERHUB_CREDENTIALS_PSW} | docker login -u ${DOCKERHUB_CREDENTIALS_USR} --password-stdin"
            }
        }

        stage('Push to Docker Hub') {
            steps {
                sh "docker push ${IMAGE_NAME}:${TAG}"
            }
        }

        stage('Run Tests') {
            steps {
                sh "docker-compose -f ${COMPOSE_FILE} run --rm web pytest"
            }
        }

        stage('Deploy') {
            steps {
                sh "docker-compose -f ${COMPOSE_FILE} up -d web"
            }
        }
    }
}
