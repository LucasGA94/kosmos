pipeline {
    agent any

    environment {
        COMPOSE_FILE = "../docker-compose.yml"
    }

    stages {
        stage('Checkout') {
            steps {
                git branch: 'main', url: 'https://github.com/LucasGA94/kosmos.git'
            }
        }

        stage('Build Web') {
            steps {
                sh "docker-compose -f ${COMPOSE_FILE} build web"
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
