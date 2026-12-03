// M14 delivery pipeline. GitHub Actions proves every pull request; Jenkins
// promotes one tagged build to Kubernetes and proves the rollout. A failed
// stage stops the pipeline, so nothing is promoted by accident.
pipeline {
  agent any
  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }
  parameters {
    booleanParam(
      name: 'ROLLBACK',
      defaultValue: false,
      description: 'Undo the last rollout for every application workload instead of deploying.'
    )
    string(
      name: 'TAG',
      defaultValue: '',
      description: 'Image tag to build and deploy. Empty means the short git commit.'
    )
    string(
      name: 'IMAGE_PREFIX',
      defaultValue: 'registry',
      description: 'Registry prefix. Use localhost:5000 for the local registry demo.'
    )
  }
  stages {
    stage('Prepare') {
      steps {
        script {
          env.TAG = params.TAG?.trim() ? params.TAG.trim() : sh(
            script: 'git rev-parse --short HEAD',
            returnStdout: true
          ).trim()
        }
        script {
          env.IMAGE_PREFIX = params.IMAGE_PREFIX?.trim() ? params.IMAGE_PREFIX.trim() : 'registry'
        }
        echo "tag ${env.TAG} registry ${env.IMAGE_PREFIX}"
      }
    }
    stage('Verify') {
      steps {
        sh 'python jobs/validate_manifests.py'
      }
    }
    stage('Build') {
      when { expression { !params.ROLLBACK } }
      steps {
        sh './scripts/build_images.sh "$TAG" "$IMAGE_PREFIX"'
      }
    }
    stage('Push') {
      when { expression { !params.ROLLBACK } }
      steps {
        sh './scripts/push_images.sh "$TAG" "$IMAGE_PREFIX"'
      }
    }
    stage('Deploy') {
      when { expression { !params.ROLLBACK } }
      steps {
        sh './scripts/deploy_k8s.sh "$TAG" "$IMAGE_PREFIX"'
        sh 'kubectl get pods -n idea-validator'
      }
    }
    stage('Rollback') {
      when { expression { params.ROLLBACK } }
      steps {
        sh './scripts/rollback_k8s.sh all'
        sh 'kubectl get pods -n idea-validator'
      }
    }
    stage('Smoke') {
      when { expression { !params.ROLLBACK } }
      steps {
        sh './scripts/smoke_test.sh'
      }
    }
    stage('Eval') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        sh 'kubectl delete job eval -n idea-validator --ignore-not-found'
        sh 'kubectl apply -f k8s/eval-job.yaml'
        sh './scripts/check_eval.sh'
      }
    }
  }
  post {
    success {
      echo "promoted tag ${env.TAG} to idea-validator"
    }
    failure {
      echo 'Pipeline failed, nothing promoted'
    }
  }
}
