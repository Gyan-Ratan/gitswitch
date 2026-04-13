FROM python:3.12-slim

LABEL maintainer="Gyan Ratan <gofficial636@gmail.com>"
LABEL description="gitswitch — Multi-account Git manager"

RUN apt-get update && apt-get install -y \
    git \
    openssh-client \
    xclip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -e .

# Mount your SSH keys and git config as volumes:
#   -v ~/.ssh:/root/.ssh
#   -v ~/.gitconfig:/root/.gitconfig
#   -v ~/.config/git:/root/.config/git
#   -v ~/.gitswitch:/root/.gitswitch

ENTRYPOINT ["gitswitch"]
CMD []
