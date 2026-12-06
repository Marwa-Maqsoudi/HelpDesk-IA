"""Local demonstration fixtures. Run from the repository root as a module."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import func, select, text

from app.ai.retrieval.chunking import chunk_passages
from app.ai.retrieval.embeddings import encode_texts, load_embedder
from app.ai.retrieval.extraction import extract_text
from app.core.security import hash_password
from app.database import SessionLocal, engine
from app.models import (
    AnswerReview, KnowledgeChunk, KnowledgeDocument, Notification, Organization, OrganizationInvitation,
    OrganizationMember, OrganizationRequest, Plan, SimulatedPayment, Ticket, TicketAnswer, TicketAnswerSource, User,
)
from app.models.public_portal import PublicDeposit, PublicTracking
from app.models.ticket_workflow import TicketEvent, TicketProcessing, TicketPublication
from app.repositories.knowledge_repository import search_chunks
from app.schemas.knowledge import KnowledgeSearchPassage
from app.services.knowledge_indexing import model_settings, storage
from app.services.public_portal_service import digest
from app.services.subscription_service import SubscriptionService, next_month
from app.services.ticket_workflow_service import event

MARK = '[Démo synthétique HelpDesk IA v1]'
REVISION = 'e6a1c72d904b'
ACCESS_FILE = Path('data/helpdesk-demo-access.json')
ORGANIZATIONS = [
    ('technova-solutions', 'TechNova Solutions', 'Technologie', 2, 6, 10, (
        ('ACCOUNT', 'PASSWORD_RESET', 'Réinitialisation du mot de passe', 'Password reset',
         'Ouvrez la page de connexion, cliquez sur Mot de passe oublié et utilisez le lien valable 30 minutes.',
         'Open the sign-in page, choose Forgot password and use the reset link within 30 minutes.'),
        ('ACCESS', 'VPN_CONNECTION', 'Accès au VPN', 'VPN connection',
         'Vérifiez la connexion Internet et relancez le client VPN. Confirmez ensuite la demande MFA.',
         'Check your internet connection and restart the VPN client. Then approve the MFA request.'),
        ('ACCESS', 'MFA_DEVICE', 'Changement de téléphone MFA', 'MFA device change',
         'Contactez le support depuis votre adresse professionnelle pour réenregistrer votre appareil.',
         'Contact support from your work email to register a replacement authenticator.'),
        ('SOFTWARE', 'UPDATE_FAILED', 'Échec de mise à jour', 'Software update failed',
         'Redémarrez le poste et relancez la mise à jour depuis le centre logiciel.',
         'Restart your workstation and retry the update from the software center.'),
    )),
    ('shopease', 'ShopEase', 'Commerce en ligne', 2, 5, 9, (
        ('ORDERS', 'DELIVERY_TRACKING', 'Suivi de livraison', 'Delivery tracking',
         'Ouvrez Mes commandes et sélectionnez Suivre le colis. Le statut peut prendre un jour à se mettre à jour.',
         'Open My orders and select Track package. Carrier updates can take up to one day.'),
        ('ORDERS', 'RETURN_REQUEST', 'Demande de retour', 'Return request',
         'Sélectionnez Retourner un article dans votre commande, puis imprimez le bordereau fourni.',
         'Select Return an item from the order page and print the return label.'),
        ('BILLING', 'INVOICE_COPY', 'Copie de facture', 'Invoice copy',
         'Ouvrez la commande concernée puis choisissez Télécharger la facture.',
         'Open the relevant order and choose Download invoice.'),
        ('BILLING', 'PAYMENT_PENDING', 'Paiement en attente', 'Pending payment',
         'Vérifiez le statut dans Mes commandes avant de tenter un nouveau paiement.',
         'Check your order status in My orders before attempting another payment.'),
    )),
    ('educonnect', 'EduConnect', 'Formation en ligne', 1, 1, 6, (
        ('COURSES', 'COURSE_ACCESS', 'Accès à une formation', 'Course access',
         'Vérifiez que votre inscription apparaît dans Mes cours et contactez le secrétariat si nécessaire.',
         'Check My courses for your enrolment and contact the registrar if it is missing.'),
        ('COURSES', 'VIDEO_PLAYBACK', 'Lecture du cours vidéo', 'Course video playback',
         'Essayez un navigateur récent et réduisez la définition vidéo si la connexion est lente.',
         'Use a current browser and select a lower video resolution if your connection is slow.'),
        ('ASSESSMENT', 'ASSIGNMENT_UPLOAD', 'Dépôt de devoir', 'Assignment upload',
         'Utilisez un fichier PDF et vérifiez que la page de confirmation affiche un accusé de dépôt.',
         'Upload a PDF and check the confirmation page for a submission receipt.'),
        ('CERTIFICATES', 'DOWNLOAD_CERTIFICATE', 'Téléchargement du certificat', 'Certificate download',
         'Une fois le parcours terminé, ouvrez Mes attestations pour télécharger le certificat.',
         'After completing the course, open My certificates to download the certificate.'),
    )),
]
ARTICLE_TYPES = ['Procédure guidée', 'Diagnostic et escalade', 'FAQ opérationnelle']
CUSTOMERS = [
    'Amine', 'Lina', 'Youssef', 'Meriem', 'Nora', 'Idriss', 'Sara', 'Adam', 'Inès', 'Mehdi',
    'Salma', 'Hugo', 'Jade', 'Nassim', 'Leïla', 'Sami', 'Maya', 'Thomas', 'Aya', 'Omar',
    'Camille', 'Nadia', 'Lucas', 'Rania', 'Nabil', 'Clara', 'Sofia', 'Noah', 'Malak', 'Yanis',
    'Hana', 'Emma', 'Ilyas', 'Nina', 'Rayan', 'Louise', 'Ismail', 'Alice', 'Tariq', 'Dina',
]


def check_target(db):
    if (engine.url.host, engine.url.port, engine.url.database) not in {
        ('localhost', 5432, 'helpdesk_ia'), ('127.0.0.1', 5432, 'helpdesk_ia')
    }:
        raise RuntimeError('La cible doit être le PostgreSQL principal local sur 5432.')
    target = db.execute(text('select current_database(), inet_server_port(), version_num from alembic_version')).one()
    if tuple(target) != ('helpdesk_ia', 5432, REVISION):
        raise RuntimeError('La base, le port ou la révision PostgreSQL ne correspondent pas.')
    if not db.scalar(select(func.count(User.id)).where(User.is_platform_admin, User.is_active)):
        raise RuntimeError('Aucun Platform Admin actif détecté.')


def verify_backup(path, expected):
    backup_dir = Path('data/backups').resolve()
    if path.resolve().parent != backup_dir or not path.name.startswith('helpdesk_before_demo_'):
        raise RuntimeError('Utiliser la sauvegarde de démonstration vérifiée dans data/backups.')
    age = datetime.now(timezone.utc).timestamp() - path.stat().st_mtime
    with path.open('rb') as stream:
        if not 0 <= age < 86400 or stream.read(5) != b'PGDMP':
            raise RuntimeError('La sauvegarde doit être récente et au format PostgreSQL custom.')
        stream.seek(0)
        if file_digest(stream, 'sha256').hexdigest() != expected.lower():
            raise RuntimeError('Empreinte de sauvegarde incorrecte.')


def account_specs(organization):
    slug, _, _, admins, agents, _, _ = organization
    for role, count, tag in [('owner', 1, 'owner'), ('admin', admins, 'admin'), ('member', agents, 'agent')]:
        for number in range(1, count + 1):
            yield role, number, f'{tag}{number}@{slug}.example.com'


def access_data():
    emails = [email for org in ORGANIZATIONS for _, _, email in account_specs(org)]
    if ACCESS_FILE.exists():
        data = json.loads(ACCESS_FILE.read_text(encoding='utf-8'))
        if data.keys() != set(emails) or any(not isinstance(value, str) or len(value) < 20 for value in data.values()):
            raise RuntimeError('Le fichier local des identifiants ne correspond pas au jeu de démo.')
        return data
    data = {email: token_urlsafe(21) for email in emails}
    with os.fdopen(os.open(ACCESS_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2)
    return data


def add_billing(db, org, owner, now, opened, pro):
    service = SubscriptionService(db, org.id)
    subscription = service.initialize(opened)
    plan = db.get(Plan, 'pro')
    if not pro:
        return
    # Fixtures historiques sans déclencher les rappels ni les courriels transactionnels courants.
    activation = opened + timedelta(days=1)
    subscription.plan_code = 'pro'
    subscription.starts_at = activation
    at, end, operation = activation, next_month(activation), 'upgrade'
    subscription.ends_at = end
    cycle = 0
    while True:
        key = f'demo-v1:{org.slug}:{cycle}'
        paid = SimulatedPayment(
            organization_id=org.id, actor_id=owner.id, mode='academic', operation=operation,
            status='success', amount=plan.price, currency=plan.currency,
            reference=str(uuid5(NAMESPACE_URL, key)), idempotency_key=key, created_at=at, confirmed_at=at,
        )
        db.add(paid)
        db.flush()
        service.record('activated' if cycle == 0 else 'renewed', 'free' if cycle == 0 else 'pro',
                       'pro', at, owner.id, paid.id, end)
        if end > now + timedelta(days=4):
            break
        cycle += 1
        at, end, operation = end - timedelta(days=4), next_month(end), 'renew'
    subscription.ends_at = end
    key = f'demo-v1:{org.slug}:failed'
    db.add(SimulatedPayment(
        organization_id=org.id, actor_id=owner.id, mode='academic', operation='renew',
        status='failed', amount=plan.price, currency=plan.currency, reference=str(uuid5(NAMESPACE_URL, key)),
        idempotency_key=key, created_at=now - timedelta(days=1),
    ))
    db.flush()


def add_documents(db, org, owner, count, topics, opened, model, model_id, written):
    staged = []
    for index in range(count):
        category, intent, title, english, fr, en = topics[index % len(topics)]
        variant = ARTICLE_TYPES[index // len(topics)]
        details = (
            'Vérifiez les conditions du compte avant de lancer la procédure. Dans le ticket, indiquez le résultat de chaque étape.',
            'En cas d’échec, relevez le message exact, la date et l’appareil concerné, puis transférez au référent de permanence.',
            'Confirmez si le problème est reproductible. Pour une demande urgente, précisez l’impact et le nombre de personnes concernées.',
        )[index // len(topics)]
        article = f'# {title} — {variant}\n\n{fr}\n\n{en}\n\n{details}\n\n{MARK}\n'.encode()
        chunks = chunk_passages(extract_text(article, 'md'), model.tokenizer, max_tokens=112, overlap=20)
        filename = f'{index+1:02d}-{intent.lower().replace("_", "-")}.md'
        staged.append((filename, article, chunks))
    vectors = iter(encode_texts(model, [chunk.text for _, _, chunks in staged for chunk in chunks]))
    for filename, article, chunks in staged:
        SubscriptionService(db, org.id).check_document()
        key = storage().save(org.id, 'md', article)
        written.append((org.id, key))
        doc = KnowledgeDocument(
            organization_id=org.id, uploaded_by=owner.id, filename=filename, file_type='md', file_size=len(article),
            storage_key=key, checksum=sha256(article).hexdigest(), status='ready', created_at=opened,
            updated_at=opened, processed_at=opened,
        )
        db.add(doc)
        db.flush()
        for index, chunk in enumerate(chunks):
            db.add(KnowledgeChunk(
                document_id=doc.id, content=chunk.text, chunk_index=index, page_number=chunk.page_number,
                section_title=chunk.section_title, token_count=chunk.token_count, embedding=next(vectors),
                embedding_model=model_id, created_at=opened,
            ))
    db.flush()


def add_history(db, ticket, owner, actor, status, index, created, reply, passages):
    def record(kind, at, *, user=None, public=False, details=None):
        row = TicketEvent(ticket_id=ticket.id, organization_id=ticket.organization_id, kind=kind,
                          actor_type='user' if user else 'system', actor_id=user, details=details or {},
                          public=public, at=at)
        db.add(row)
        return row

    record('created', created, public=True)
    record('confirmed', created + timedelta(minutes=1), public=True)
    assigned_at = created + timedelta(minutes=2)
    if index < 20:
        event(db, ticket, 'assigned', actor=owner.id, details={'assigned_to': actor.id}).at = assigned_at
    else:
        record('assigned', assigned_at, user=owner.id, details={'assigned_to': actor.id})
    record('classified', created + timedelta(minutes=4), details={'provenance': 'synthetic-demo'})
    if status != 'pending':
        record('started', created + timedelta(minutes=15), user=actor.id, public=True)

    if index % 6 == 5 and status in {'pending', 'in_progress'}:
        return
    if status in {'resolved', 'closed'}:
        decision = ['accepted', 'corrected', 'manual'][index // 4 % 3]
    else:
        decision = ['pending', 'accepted', 'corrected', 'rejected'][index // 4 % 4]
    generated = created + timedelta(minutes=20)
    is_manual = decision == 'manual'
    answer = TicketAnswer(
        ticket_id=ticket.id, requested_by=actor.id, origin='manual' if is_manual else 'ai',
        workflow_cycle=0, generation_status='generated', review_status='accepted' if is_manual else decision,
        language=ticket.language, generated_text=None if is_manual else f'[Brouillon synthétique] {reply}',
        model_name=None if is_manual else 'synthetic-demo', model_version=None if is_manual else 'demo-seed-v1',
        created_at=generated, updated_at=generated,
    )
    db.add(answer)
    db.flush()
    if not is_manual:
        answer.rag_dependencies = [item.model_dump(mode='json') for item in passages]
        for item in passages:
            db.add(TicketAnswerSource(
                answer_id=answer.id, chunk_id=item.chunk_id, document_id=item.document_id,
                document_name=item.document_name, section_title=item.section_title, page_number=item.page_number,
                retrieval_score=item.score, rank=item.rank, source_excerpt=item.content,
            ))
        db.add(TicketProcessing(ticket_id=ticket.id, state='completed', stage='generating',
                                revision=uuid5(NAMESPACE_URL, f'demo:processing:{ticket.id}').hex,
                                due_at=generated, result='generated'))
        record('processing_completed', generated, details={'answer_id': answer.id, 'result': 'generated', 'provenance': 'synthetic-demo'})
    if decision != 'pending':
        reviewed = generated + timedelta(minutes=10)
        revised = None
        if decision in {'corrected', 'manual'}:
            revised = reply
        db.add(AnswerReview(ticket_answer_id=answer.id, reviewed_by=actor.id, decision=decision, corrected_text=revised,
                            comment=MARK, created_at=reviewed))
        record('answer_rejected' if decision == 'rejected' else 'answer_drafted' if is_manual else 'answer_reviewed',
               reviewed, user=actor.id, details={'answer_id': answer.id, 'decision': decision})
        ticket.business_version += 1
    if status in {'resolved', 'closed'}:
        validated = created + timedelta(minutes=45)
        published = created + timedelta(hours=1)
        final = answer.generated_text if decision == 'accepted' else reply
        answer.validated_at, answer.validated_by, answer.updated_at = validated, actor.id, validated
        record('answer_validated', validated, user=actor.id, details={'answer_id': answer.id})
        publication = TicketPublication(ticket_id=ticket.id, answer_id=answer.id, cycle=0,
                                        text=final, actor_id=actor.id, at=published)
        db.add(publication)
        db.flush()
        ticket.latest_publication_id, ticket.final_response, ticket.resolved_at = publication.id, final, published
        ticket.business_version += 2
        record('published', published, user=actor.id, public=True, details={'publication_id': publication.id})
        if status == 'closed':
            ticket.business_version += 1
            record('closed', created + timedelta(minutes=85), user=actor.id, public=True)


def add_tickets(db, org, owner, agents, topics, org_index, now, model, model_id):
    queries = [(intent, language, f'{title} {fr}' if language == 'fr' else f'{english} {en}')
               for _, intent, title, english, fr, en in topics for language in ('fr', 'en')]
    vectors = encode_texts(model, [question for _, _, question in queries])
    sources = {}
    for (intent, language, _), vector in zip(queries, vectors, strict=True):
        sources[intent, language] = [
            KnowledgeSearchPassage(
                chunk_id=chunk.id, document_id=chunk.document_id, document_name=filename,
                page_number=chunk.page_number, section_title=chunk.section_title, content=chunk.content,
                score=score, rank=rank,
            )
            for rank, (chunk, filename, score) in enumerate(
                search_chunks(db, org.id, vector, model_id, 2, 0.45), start=1
            )
        ]
        if not sources[intent, language]:
            raise RuntimeError(f'Aucune source pertinente pour {org.slug}/{intent}/{language}.')
    for index in range(50):
        # Les derniers jours sont surreprésentés et chaque dossier reste daté dans le passé.
        age = index // 3 if index < 18 else 8 + (index - 18) * 81 // 32
        created = now - timedelta(days=age, hours=3, minutes=index * 4)
        category, intent, title, english, fr, en = topics[(index // 4 + org_index) % len(topics)]
        language = 'en' if (index + org_index) % 3 == 0 else 'fr'
        subject = english if language == 'en' else title
        customer = (index + org_index * 13) % len(CUSTOMERS)
        requester = f'{CUSTOMERS[customer]} Démo'
        email = f'client{customer+1:02d}@helpdesk-demo.example.com'
        description = (
            f'I need assistance with {english.lower()}. I tried again on my work device and the issue persists.'
            if language == 'en' else
            f'Je rencontre un problème concernant {title.lower()}. Après une nouvelle tentative, le problème persiste.'
        )
        actor = agents[0] if index < 34 or len(agents) == 1 else agents[1 + index % (len(agents) - 1)]
        status = ['pending', 'in_progress', 'resolved', 'closed'][index % 4]
        priority = ['low', 'medium', 'high', 'medium', 'critical'][index % 5]
        quota_at = SubscriptionService(db, org.id, now=created).consume_ticket()
        if quota_at.date() != created.date():
            raise RuntimeError('Date de quota inattendue.')
        ticket = Ticket(
            organization_id=org.id, assigned_to=actor.id, requester_name=requester, requester_email=email,
            subject=f'{subject} · DEMO-{org_index+1}-{index+1:02d}', description=description, status=status,
            category=category, intent=intent, urgency=priority, language=language, channel='form', portal_origin='external',
            business_version=1 if status == 'pending' else 2, workflow_cycle=0, classification_status='classified',
            classification_details={'model_version': 'demo-seed-v1', 'provenance': 'synthetic-demo', 'manual_fields': []},
            classified_at=created + timedelta(minutes=4), created_at=created, updated_at=created + timedelta(minutes=90),
        )
        db.add(ticket)
        db.flush()
        reference = uuid5(NAMESPACE_URL, f'demo:{org.slug}:{index}').hex
        db.add(PublicDeposit(
            organization_id=org.id, email=email, name=requester, subject=ticket.subject, description=description,
            locale=language, confirmation_hash=digest(token_urlsafe(32)), confirmed_at=created + timedelta(minutes=1),
            expires_at=created + timedelta(days=1), ticket_id=ticket.id,
        ))
        db.add(PublicTracking(ticket_id=ticket.id, reference=reference, verified_email=email, locale=language,
                              link_hash=digest(token_urlsafe(32)), link_expires_at=created))
        add_history(db, ticket, owner, actor, status, index, created, en if language == 'en' else fr, sources[intent, language])


def seed(db, model, model_id, passwords, now, written):
    opened = now - timedelta(days=94)
    for index, spec in enumerate(ORGANIZATIONS):
        slug, name, industry, _, _, count, topics = spec
        org = Organization(slug=slug, name=name, email=f'support@{slug}.example.com', is_active=True,
                           organization_type=industry, description=MARK, created_at=opened, updated_at=now,
                           public_description=f'Centre de support fictif pour {name}. Données de démonstration.')
        db.add(org)
        db.flush()
        records = list(account_specs(spec))
        owner = User(full_name=f'Owner démo · {name}', email=records[0][2],
                     password_hash=hash_password(passwords[records[0][2]]), created_at=opened)
        db.add(owner)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role='owner', joined_at=opened))
        add_billing(db, org, owner, now, opened, pro=index < 2)
        agents = []
        for role, number, email in records[1:]:
            SubscriptionService(db, org.id).check_member(role)
            label = 'Agent' if role == 'member' else 'Admin'
            user = User(full_name=f'{label} démo {number:02d} · {name}', email=email,
                        password_hash=hash_password(passwords[email]), created_at=opened)
            db.add(user)
            db.flush()
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=role, joined_at=opened))
            db.flush()
            if role == 'member':
                agents.append(user)
        add_documents(db, org, owner, count, topics, opened + timedelta(days=2), model, model_id, written)
        add_tickets(db, org, owner, agents, topics, index, now, model, model_id)
        db.add(OrganizationRequest(
            name=name, email=org.email, requested_by=owner.id, slug=slug, organization_type=industry,
            description=MARK, status='approved', reviewed_at=opened, organization_id=org.id, created_at=opened,
        ))
        # Les invitations historiques n’occupent aucune place active sur Free.
        for inv_status in ['expired', 'revoked'] + (['pending'] if index < 2 else []):
            if inv_status == 'pending':
                SubscriptionService(db, org.id).check_member('member', invitation=True)
            db.add(OrganizationInvitation(
                organization_id=org.id, email=f'invite-{inv_status}@{slug}.example.com', role='member', status=inv_status,
                invited_by=owner.id, token_hash=digest(token_urlsafe(32)), created_at=now - timedelta(days=2),
                expires_at=now + timedelta(days=2) if inv_status == 'pending' else now - timedelta(days=1),
            ))
    for name, slug in [('Atlas Services (démo)', 'demo-atlas'), ('Studio Horizon (démo)', 'demo-horizon')]:
        applicant = f'contact@{slug}.example.com'
        db.add(OrganizationRequest(
            name=name, email=applicant, slug=slug, applicant_email=applicant, applicant_name='Candidat démo',
            applicant_password_hash=hash_password(token_urlsafe(21)), organization_type='Services',
            description=MARK, status='pending', created_at=now - timedelta(days=1),
        ))
    db.flush()


def summary(db, orgs):
    ids = [org.id for org in orgs]
    tickets = select(Ticket.id).where(Ticket.organization_id.in_(ids), Ticket.subject.contains(' · DEMO-'))
    def count(model, predicate):
        return db.scalar(select(func.count()).select_from(model).where(predicate))
    roles = dict(db.execute(select(OrganizationMember.role, func.count()).where(
        OrganizationMember.organization_id.in_(ids)).group_by(OrganizationMember.role)).all())
    return {
        'organizations': len(orgs),
        'memberships': roles,
        'clients': db.scalar(select(func.count(func.distinct(Ticket.requester_email))).where(Ticket.id.in_(tickets))),
        'tickets': count(Ticket, Ticket.id.in_(tickets)),
        'documents_ready': count(KnowledgeDocument, KnowledgeDocument.organization_id.in_(ids) & (KnowledgeDocument.status == 'ready')),
        'events': count(TicketEvent, TicketEvent.ticket_id.in_(tickets)),
        'answers': count(TicketAnswer, TicketAnswer.ticket_id.in_(tickets)),
        'publications': count(TicketPublication, TicketPublication.ticket_id.in_(tickets)),
        'notifications': count(Notification, Notification.ticket_id.in_(tickets)),
        'invitations': count(OrganizationInvitation, OrganizationInvitation.organization_id.in_(ids)),
        'payments': count(SimulatedPayment, SimulatedPayment.organization_id.in_(ids)),
        'requests': count(OrganizationRequest, OrganizationRequest.description == MARK),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    verify_backup(args.backup, args.sha256)
    with SessionLocal.begin() as db:
        check_target(db)
        db.execute(text("select pg_advisory_xact_lock(hashtext('helpdesk-demo-seed-v1'))"))
        slugs = [spec[0] for spec in ORGANIZATIONS]
        query = select(Organization).where(Organization.slug.in_(slugs) | Organization.name.in_([spec[1] for spec in ORGANIZATIONS]))
        existing = list(db.scalars(query))
        if existing:
            if len(existing) != len(slugs) or any(org.description != MARK or org.slug not in slugs for org in existing):
                raise RuntimeError('Collision de noms ou de slugs. Aucune donnée existante ne sera réutilisée.')
            print(json.dumps({'result': 'already_seeded', **summary(db, existing)}))
            return
        emails = [email for org in ORGANIZATIONS for _, _, email in account_specs(org)]
        if db.scalar(select(User.id).where(User.email.in_(emails)).limit(1)):
            raise RuntimeError('Une adresse de compte de démonstration existe déjà.')
        path, model_id = model_settings()
        model = load_embedder(path)
        now = datetime.now(timezone.utc).replace(microsecond=0)
        passwords = access_data()
        written = []
        try:
            report = insert_and_verify(db, query, model, model_id, passwords, now, written)
        except Exception:
            db.rollback()
            for org_id, key in written:
                storage().remove(org_id, key)
            raise
    print(json.dumps({'result': 'inserted', **report}))


def insert_and_verify(db, query, model, model_id, passwords, now, written):
    seed(db, model, model_id, passwords, now, written)
    report = summary(db, list(db.scalars(query)))
    expected = {'organizations': 3, 'memberships': {'owner': 3, 'admin': 5, 'member': 12},
                'clients': 40, 'tickets': 150, 'documents_ready': 25, 'notifications': 60,
                'invitations': 8, 'requests': 5}
    for key, value in expected.items():
        if report[key] != value:
            raise RuntimeError(f'Contrôle de cohérence avant commit échoué pour {key}: {report[key]!r}')
    return report


if __name__ == '__main__':
    main()
