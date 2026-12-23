import { EditionDetail } from "../../features/editions/EditionDetail";
interface Props {
  identifier: string;
}
const EditionPage = ({ identifier }: Props) => (
  <EditionDetail key={identifier} identifier={identifier} />
);
export { EditionPage };
