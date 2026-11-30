pipeline {
  agent any
  environment {
    TAG = "${env.GIT_COMMIT.take(7)}"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Build') {
      steps {
        sh 'docker build -f services/gateway/Dockerfile -t registry/gateway:$TAG .'
        sh 'docker build -f services/verdict/Dockerfile -t registry/verdict:$TAG .'
      }
    }
    stage('Push') { steps { sh './scripts/push_images.sh $TAG' } }
    stage('Deploy') {
      steps {
        sh 'kubectl set image deploy/gateway gateway=registry/gateway:$TAG -n idea-validator'
        sh 'kubectl set image deploy/verdict verdict=registry/verdict:$TAG -n idea-validator'
        sh 'kubectl rollout status deploy/gateway -n idea-validator'
      }
    }
    stage('Smoke') { steps { sh './scripts/smoke_test.sh' } }
    stage('Eval') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        sh 'kubectl apply -f k8s/eval-job.yaml && ./scripts/check_eval.sh'
      }
    }
  }
  post {
    failure { echo 'Pipeline failed, nothing promoted' }
  }
}
