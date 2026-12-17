// TeamNet - Jenkins CI/CD pipeline (owner: Brian)
//
// What it does on every new commit to GitHub:
//   1. Checkout   - Jenkins pulls the latest code from the GitHub repo
//   2. Install    - makes a clean Python virtual environment and installs requirements
//   3. Lint       - flake8 stops the build on syntax errors / undefined names
//   4. Unit tests - pytest runs every test and writes a JUnit report Jenkins can show
//   5. Smoke run  - runs the dashboard once in --demo mode to prove the app starts
//   Afterwards the result (SUCCESS / FAILURE) is posted to the Webex room.
//
// Trigger: Jenkins checks GitHub every 2 minutes (Poll SCM) and builds when there
// is a new commit. A GitHub webhook can replace polling if Jenkins has a public URL.
//
// Works on Windows (bat) and Linux/Docker (sh) Jenkins agents.
// On Windows, set a global environment variable PYTHON in
// Manage Jenkins > System > Global properties to the full path of python.exe.

def run(String cmd) {
    if (isUnix()) { sh cmd } else { bat cmd }
}

// Python inside the project's virtual environment (path differs on Windows and Linux)
def venvPy() {
    return isUnix() ? '.venv/bin/python' : '.venv\\Scripts\\python.exe'
}

pipeline {
    agent any

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        // Windows consoles use an old text encoding; force UTF-8 so the dashboard can print
        PYTHONUTF8 = '1'
        PYTHONIOENCODING = 'utf-8'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }
        stage('Install') {
            steps {
                script {
                    def basePython = env.PYTHON ?: (isUnix() ? 'python3' : 'py')
                    run("\"${basePython}\" -m venv .venv")
                    run("${venvPy()} -m pip install --upgrade pip")
                    run("${venvPy()} -m pip install -r requirements-dev.txt")
                }
            }
        }
        stage('Lint') {
            steps {
                script { run("${venvPy()} -m flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics") }
            }
        }
        stage('Unit tests') {
            steps {
                script { run("${venvPy()} -m pytest -v --junitxml=reports/junit.xml") }
            }
        }
        stage('Smoke run') {
            steps {
                script { run("${venvPy()} main.py --demo --no-webex") }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/junit.xml'
        }
        success { script { notifyWebex('SUCCESS') } }
        failure { script { notifyWebex('FAILURE') } }
    }
}

// Posts the build result to Webex. If the credentials are not set up in Jenkins,
// the build still passes or fails on its own merits.
def notifyWebex(String status) {
    try {
        withCredentials([string(credentialsId: 'WEBEX_TOKEN', variable: 'WEBEX_TOKEN'),
                         string(credentialsId: 'WEBEX_ROOM_ID', variable: 'WEBEX_ROOM_ID')]) {
            run("${venvPy()} ci_notify.py ${status}")
        }
    } catch (err) {
        echo "Webex notification skipped: ${err}"
    }
}
