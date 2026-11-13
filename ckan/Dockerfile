FROM ckan/ckan-base:2.11

# The base image runs as the unprivileged user "ckan"; installing packages needs root.
# Switched back to "ckan" further down.
USER root

# Install any extensions needed by your CKAN instance
# See Dockerfile.dev for more details and examples

### Pinned third-party extensions (versions tested with ckanext-dprod) ###
# To upgrade: change the commit, rebuild, and re-test the data product and dataset forms.
# ckanext-dcat v2.4.5 (+2 CI-only commits)
ARG CKANEXT_DCAT_REF=55f5bcc5998ef1e579e8bc6fea72336bdbbd2bb8
# ckanext-scheming master after release-3.1.0
ARG CKANEXT_SCHEMING_REF=de22cc4ecf091ef50cd473be2b6baa767c7ff2d4
RUN pip3 install "ckanext-dcat @ git+https://github.com/ckan/ckanext-dcat.git@${CKANEXT_DCAT_REF}" && \
    pip3 install -r "https://raw.githubusercontent.com/ckan/ckanext-dcat/${CKANEXT_DCAT_REF}/requirements.txt" && \
    pip3 install "ckanext-scheming @ git+https://github.com/ckan/ckanext-scheming.git@${CKANEXT_SCHEMING_REF}"

### Our own extension ###
# Comes from ../src via the "extensions" build context (see docker-compose.yml)
COPY --chown=ckan-sys:ckan-sys --from=extensions ckanext-dprod ${APP_DIR}/src_extensions/ckanext-dprod
RUN pip3 install ${APP_DIR}/src_extensions/ckanext-dprod

# Copy custom initialization scripts
COPY --chown=ckan-sys:ckan-sys docker-entrypoint.d/* /docker-entrypoint.d/

# Apply any patches needed to CKAN core or any of the built extensions (not the
# runtime mounted ones)
COPY --chown=ckan-sys:ckan-sys patches ${APP_DIR}/patches

USER ckan

RUN for d in $APP_DIR/patches/*; do \
        if [ -d $d ]; then \
            for f in `ls $d/*.patch | sort -g`; do \
                cd $SRC_DIR/`basename "$d"` && echo "$0: Applying patch $f to $SRC_DIR/`basename $d`"; patch -p1 < "$f" ; \
            done ; \
        fi ; \
    done
